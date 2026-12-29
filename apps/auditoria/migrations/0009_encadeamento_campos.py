"""E9: campos da sequência de eventos (número e assinatura) e os tipos de evento da etapa."""

from django.db import migrations, models

TIPOS = [
    ("LOGIN_SUCESSO", "Login com sucesso"),
    ("LOGIN_FALHA", "Falha de login"),
    ("LOGOUT", "Logout"),
    ("CONTA_BLOQUEADA", "Conta bloqueada por tentativas"),
    ("LOGIN_DESBLOQUEADO", "Login desbloqueado por um administrador"),
    ("USUARIO_CRIADO", "Usuário criado"),
    ("USUARIO_ALTERADO", "Usuário alterado"),
    ("USUARIO_DESATIVADO", "Usuário desativado"),
    ("USUARIO_REATIVADO", "Usuário reativado"),
    ("CONVITE_ENVIADO", "Convite de acesso enviado"),
    ("SENHA_ALTERADA", "Senha alterada pelo próprio usuário"),
    ("SENHA_REDEFINICAO_PEDIDA", "Redefinição de senha pedida"),
    ("SENHA_DEFINIDA", "Senha definida por link (convite ou redefinição)"),
    ("CADASTRO_CRIADO", "Cadastro criado (curso, turma, disciplina ou diário)"),
    ("CADASTRO_ALTERADO", "Cadastro alterado"),
    ("CADASTRO_EXCLUIDO", "Cadastro excluído"),
    ("COORDENACAO_ADICIONADA", "Coordenador vinculado a curso"),
    ("COORDENACAO_REMOVIDA", "Coordenador desvinculado de curso"),
    ("IMPORTACAO_RECEBIDA", "Boletim em PDF recebido"),
    ("IMPORTACAO_FALHOU", "Leitura de boletim falhou"),
    ("CAROMETRO_RECEBIDO", "Carômetro da turma recebido (fotos dos estudantes)"),
    ("VERSAO_REGISTRADA", "Notas de um boletim registradas (aguardando confirmação)"),
    ("VERSAO_CONFIRMADA", "Versão de notas confirmada"),
    ("VERSAO_VIGENTE_ALTERADA", "Versão vigente de um diário trocada"),
    ("VERSAO_DESCARTADA", "Versão de notas descartada antes da confirmação"),
    ("RELATORIO_GERADO", "Relatório ou exportação gerada"),
    ("RELATORIO_BAIXADO", "Relatório da fila baixado"),
    ("RELATORIO_FALHOU", "Geração de relatório falhou"),
    ("CLIENTE_API_CRIADO", "Credencial da API criada"),
    ("CLIENTE_API_REVOGADO", "Credencial da API revogada"),
    ("CLIENTE_API_USADO", "Credencial da API usada"),
    ("TOKEN_API_RECUSADO", "Token da API recusado"),
    ("ACESSO_NEGADO", "Acesso negado a quem estava logado"),
    ("LIMITE_ATINGIDO", "Limite de tentativas atingido"),
    ("PARAMETRO_DEFINIDO", "Parâmetro de regra definido"),
    ("AUDITORIA_EXPORTADA", "Auditoria exportada"),
    ("AUDITORIA_VERIFICADA", "Integridade da auditoria verificada"),
    ("AUDITORIA_EXPURGADA", "Eventos antigos apagados pelo prazo de guarda"),
]


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0008_e8_api")]

    operations = [
        migrations.AlterModelOptions(
            name="eventoauditoria",
            options={
                "ordering": ["-numero"],
                "verbose_name": "evento de auditoria",
                "verbose_name_plural": "eventos de auditoria",
            },
        ),
        migrations.AlterField(
            model_name="eventoauditoria",
            name="tipo",
            field=models.CharField(
                "tipo", choices=TIPOS, db_index=True, max_length=40
            ),
        ),
        migrations.AddField(
            model_name="eventoauditoria",
            name="numero",
            field=models.BigIntegerField("número", null=True, editable=False),
        ),
        migrations.AddField(
            model_name="eventoauditoria",
            name="assinatura",
            field=models.CharField("assinatura", max_length=64, default="", editable=False),
        ),
    ]
