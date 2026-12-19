// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// O app (Rust) chama mostrar("texto", erro) enquanto o Estúdio abre. O texto entra como texto, nunca como HTML.
window.mostrar = function (texto, erro) {
  var alvo = document.getElementById("status");
  if (!alvo) return;
  alvo.textContent = String(texto);
  alvo.className = erro ? "erro" : "";
};
