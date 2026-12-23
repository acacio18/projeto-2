// SUAP V2: envia os e-mails do site (convite e redefinição de senha) pela conta Google de quem
// publicar este script. Usado no servidor do Render, que bloqueia o SMTP (docs/implantacao/render.md).
//
// Como publicar:
// 1. script.google.com → Novo projeto → apague o conteúdo e cole este arquivo inteiro;
// 2. troque COLE_AQUI_A_CHAVE pela chave do arquivo %USERPROFILE%\.suap_v2\apps_script_chave.txt
//    (a mesma vai na variável DJANGO_EMAIL_APPS_SCRIPT_CHAVE do Render; nunca no repositório);
// 3. Implantar → Nova implantação → tipo "App da Web" → Executar como: "Eu";
//    Quem pode acessar: "Qualquer pessoa" → Implantar → autorize o acesso ao Gmail;
// 4. copie o URL do app da Web (termina em /exec) para DJANGO_EMAIL_APPS_SCRIPT_URL.

var CHAVE = 'COLE_AQUI_A_CHAVE';

function doPost(e) {
  var dados;
  try {
    dados = JSON.parse(e.postData.contents);
  } catch (erro) {
    return responder({ ok: false, erro: 'pedido inválido' });
  }
  if (CHAVE === 'COLE_AQUI_A_CHAVE' || dados.chave !== CHAVE) {
    return responder({ ok: false, erro: 'chave recusada' });
  }
  var opcoes = { name: dados.nome || 'SUAP V2' };
  if (dados.html) {
    opcoes.htmlBody = dados.html;
  }
  MailApp.sendEmail(dados.para.join(','), dados.assunto, dados.texto, opcoes);
  return responder({ ok: true });
}

function responder(objeto) {
  return ContentService.createTextOutput(JSON.stringify(objeto)).setMimeType(ContentService.MimeType.JSON);
}
