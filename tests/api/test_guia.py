"""Os comandos do guia ``docs/design/api.md`` rodam de verdade, com o curl, num servidor de teste."""

import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
from django.core.cache import cache

from tests.apoio import boletins
from tests.relatorios.conftest import montar_escola

GUIA = Path(__file__).resolve().parents[2] / "docs" / "design" / "api.md"


@pytest.mark.django_db(transaction=True)
@pytest.mark.skipif(not shutil.which("curl"), reason="precisa do curl")
def test_comandos_do_guia(live_server, credencial, tmp_path):
    cache.clear()
    escola = montar_escola()
    diario = escola["diarios"][0]
    token = credencial(escola["professor"])["headers"]["Authorization"].removeprefix("Bearer ")
    shutil.copy(boletins.BOLETIM_EXEMPLO, tmp_path / "boletim.pdf")
    blocos = re.findall(r"```bash\n(.*?)```", GUIA.read_text(encoding="utf-8"), re.DOTALL)
    comandos = "".join(blocos).splitlines()
    assert len(comandos) == 6
    for comando in comandos:
        for nome, valor in (("ENDERECO", live_server.url), ("TOKEN", token), ("DIARIO", str(diario.pk))):
            comando = comando.replace(nome, valor)
        feito = subprocess.run(shlex.split(comando), cwd=tmp_path, capture_output=True, timeout=60)
        assert feito.returncode == 0, (comando, feito.stderr.decode(errors="replace"))
    assert (tmp_path / "relatorio.xlsx").read_bytes().startswith(b"PK")
