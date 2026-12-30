from datetime import datetime, time, timedelta

from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.urls import register_converter

from apps.ops.enderecos import Matricula

ROTINA = "rotina-diaria-de-seguranca"
SINAL = "sinal-de-vida-da-fila"
HORA_DA_ROTINA = time(3, 0)


def agendar_rotina(sender, **kwargs):
    """Deixa a rotina diária e o sinal de vida na agenda da fila. Roda depois do ``migrate`` e não duplica."""
    from django.utils import timezone
    from django_q.models import Schedule

    from apps.ops.prontidao import INTERVALO_DO_SINAL

    amanha = timezone.localdate() + timedelta(days=1)
    Schedule.objects.get_or_create(
        name=ROTINA,
        defaults={
            "func": "apps.ops.rotina.diaria",
            "schedule_type": Schedule.DAILY,
            "next_run": timezone.make_aware(datetime.combine(amanha, HORA_DA_ROTINA)),
        },
    )
    Schedule.objects.get_or_create(
        name=SINAL,
        defaults={
            "func": "apps.ops.prontidao.dar_sinal",
            "schedule_type": Schedule.MINUTES,
            "minutes": INTERVALO_DO_SINAL,
            "next_run": timezone.now(),
        },
    )


class OpsConfig(AppConfig):
    name = "apps.ops"
    verbose_name = "Operação"

    def ready(self):
        register_converter(Matricula, "matricula")  # antes de qualquer urls.py ser lido
        post_migrate.connect(agendar_rotina, sender=self, dispatch_uid="ops_rotina_diaria")
