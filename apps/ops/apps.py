from datetime import datetime, time, timedelta

from django.apps import AppConfig
from django.db.models.signals import post_migrate

ROTINA = "rotina-diaria-de-seguranca"
HORA_DA_ROTINA = time(3, 0)


def agendar_rotina(sender, **kwargs):
    """Deixa a rotina diária na agenda da fila. Roda depois do ``migrate`` e não duplica."""
    from django.utils import timezone
    from django_q.models import Schedule

    amanha = timezone.localdate() + timedelta(days=1)
    Schedule.objects.get_or_create(
        name=ROTINA,
        defaults={
            "func": "apps.ops.rotina.diaria",
            "schedule_type": Schedule.DAILY,
            "next_run": timezone.make_aware(datetime.combine(amanha, HORA_DA_ROTINA)),
        },
    )


class OpsConfig(AppConfig):
    name = "apps.ops"
    verbose_name = "Operação"

    def ready(self):
        post_migrate.connect(agendar_rotina, sender=self, dispatch_uid="ops_rotina_diaria")
