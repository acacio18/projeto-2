"""E9: assina os eventos que já existem, torna a sequência obrigatória e abre a exceção do expurgo.

O gatilho que barra UPDATE fica desligado só durante a assinatura, dentro da transação da migração.
Depois ele volta a barrar tudo, com uma exceção: o DELETE do expurgo por prazo, que liga uma opção
válida só na transação dele e deixa um evento com a assinatura do último apagado.
"""

from django.db import migrations, models

from apps.auditoria import cadeia

TABELA = "auditoria_eventoauditoria"
FUNCAO = """
CREATE OR REPLACE FUNCTION auditoria_barra_alteracao() RETURNS trigger AS $$
BEGIN%s
    RAISE EXCEPTION 'auditoria_eventoauditoria: eventos de auditoria nao podem ser alterados nem apagados'
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;
"""
EXCECAO_DO_EXPURGO = """
    IF TG_OP = 'DELETE' AND current_setting('suap.expurgo_auditoria', true) = 'on' THEN
        RETURN OLD;
    END IF;"""


def assinar_existentes(apps, schema_editor):
    eventos = apps.get_model("auditoria", "EventoAuditoria").objects
    schema_editor.execute(f"ALTER TABLE {TABELA} DISABLE TRIGGER auditoria_somente_insercao")
    anterior = ""
    chaves = list(eventos.order_by("id").values_list("pk", flat=True))
    for numero, pk in enumerate(chaves, start=1):
        evento = eventos.get(pk=pk)
        evento.numero = numero
        anterior = cadeia.assinar(evento, anterior)
        eventos.filter(pk=pk).update(numero=numero, assinatura=anterior)
    schema_editor.execute(f"ALTER TABLE {TABELA} ENABLE TRIGGER auditoria_somente_insercao")


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0009_encadeamento_campos")]

    operations = [
        migrations.RunPython(assinar_existentes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="eventoauditoria",
            name="numero",
            field=models.BigIntegerField("número", unique=True, editable=False),
        ),
        migrations.AlterField(
            model_name="eventoauditoria",
            name="assinatura",
            field=models.CharField("assinatura", max_length=64, editable=False),
        ),
        migrations.RunSQL(FUNCAO % EXCECAO_DO_EXPURGO, reverse_sql=FUNCAO % ""),
    ]
