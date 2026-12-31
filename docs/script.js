const copyBtn = document.getElementById("copy-btn");
const devCmd = document.getElementById("dev-cmd");

copyBtn?.addEventListener("click", async () => {
  if (!devCmd) return;
  try {
    await navigator.clipboard.writeText(devCmd.textContent.trim());
    copyBtn.textContent = "Copiado!";
    setTimeout(() => {
      copyBtn.textContent = "Copiar comandos";
    }, 1800);
  } catch {
    copyBtn.textContent = "Não foi possível copiar";
  }
});
