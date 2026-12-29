// Botão "Copiar": leva o valor de um campo para a área de transferência e avisa que copiou.
(function () {
  "use strict";

  document.querySelectorAll("[data-copiar]").forEach(function (botao) {
    var campo = document.getElementById(botao.getAttribute("data-copiar"));
    var rotulo = botao.querySelector("[data-rotulo]");
    var aviso = document.querySelector("[data-copiado]");
    var original = rotulo.textContent;

    function avisar(texto) {
      rotulo.textContent = texto;
      aviso.textContent = texto;
      window.setTimeout(function () {
        rotulo.textContent = original;
      }, 3000);
    }

    function copiarPelaSelecao() {
      campo.focus();
      campo.select();
      // Sem HTTPS o navegador não libera a área de transferência: vale o comando antigo.
      avisar(document.execCommand("copy") ? "Copiado" : "Selecionado: use Ctrl+C");
    }

    botao.hidden = false;
    botao.addEventListener("click", function () {
      if (!navigator.clipboard) return copiarPelaSelecao();
      navigator.clipboard.writeText(campo.value).then(function () {
        avisar("Copiado");
      }, copiarPelaSelecao);
    });
  });
})();
