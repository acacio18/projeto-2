// Documentação interativa da API (Swagger UI), com o tema da página e o CSRF do login atual.
(function () {
  "use strict";

  var raiz = document.documentElement;
  var area = document.getElementById("documentacao-api");
  var csrf = document.querySelector("input[name=csrfmiddlewaretoken]").value;
  var sistemaEscuro = window.matchMedia("(prefers-color-scheme: dark)");

  function acompanharTema() {
    var tema = raiz.getAttribute("data-tema") || (sistemaEscuro.matches ? "escuro" : "claro");
    raiz.classList.toggle("dark-mode", tema === "escuro");
  }
  acompanharTema();
  new MutationObserver(acompanharTema).observe(raiz, { attributes: true, attributeFilter: ["data-tema"] });
  sistemaEscuro.addEventListener("change", acompanharTema);

  // O Swagger UI não dá nome às listas de escolha dos parâmetros nem deixa o teclado rolar os exemplos.
  function completarAcessibilidade() {
    area.querySelectorAll("tr[data-param-name] select:not([aria-label])").forEach(function (lista) {
      lista.setAttribute("aria-label", lista.closest("tr").getAttribute("data-param-name"));
    });
    area.querySelectorAll("pre:not([tabindex])").forEach(function (exemplo) {
      exemplo.setAttribute("tabindex", "0");
    });
  }
  new MutationObserver(completarAcessibilidade).observe(area, { childList: true, subtree: true });

  window.SwaggerUIBundle({
    url: area.getAttribute("data-contrato"),
    domNode: area,
    deepLinking: false, // ligado, põe um link dentro de cada botão (ruim para o teclado e o leitor de tela)
    docExpansion: "list",
    defaultModelsExpandDepth: 0,
    syntaxHighlight: false, // as cores de fábrica não têm contraste
    validatorUrl: null, // não manda o contrato para um validador externo
    requestInterceptor: function (pedido) {
      if (new URL(pedido.url, window.location.href).origin === window.location.origin) {
        pedido.headers["X-CSRFToken"] = csrf;
      }
      return pedido;
    }
  });
})();
