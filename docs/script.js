/* Copy commands */
const copyBtn = document.getElementById("copy-btn");
const devCmd = document.getElementById("dev-cmd");

copyBtn?.addEventListener("click", async () => {
  if (!devCmd) return;
  try {
    await navigator.clipboard.writeText(devCmd.textContent.trim());
    copyBtn.classList.add("copied");
    const label = copyBtn.querySelector("span");
    if (label) label.textContent = "Copiado!";
    setTimeout(() => {
      copyBtn.classList.remove("copied");
      if (label) label.textContent = "Copiar";
    }, 1800);
  } catch {
    const label = copyBtn.querySelector("span");
    if (label) label.textContent = "Erro";
  }
});

/* Mobile menu */
const menuToggle = document.getElementById("menu-toggle");
const navLinks = document.getElementById("nav-links");

menuToggle?.addEventListener("click", () => {
  const isOpen = navLinks.classList.toggle("open");
  menuToggle.classList.toggle("open", isOpen);
  menuToggle.setAttribute("aria-expanded", isOpen);
});

/* Close menu when clicking a link */
navLinks?.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", () => {
    navLinks.classList.remove("open");
    menuToggle?.classList.remove("open");
    menuToggle?.setAttribute("aria-expanded", "false");
  });
});

/* Navbar scroll effect */
const topbar = document.getElementById("topbar");

const onScroll = () => {
  if (window.scrollY > 12) {
    topbar?.classList.add("scrolled");
  } else {
    topbar?.classList.remove("scrolled");
  }
};

window.addEventListener("scroll", onScroll, { passive: true });
onScroll();

/* Scroll reveal animations */
const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("visible");
        observer.unobserve(entry.target);
      }
    });
  },
  {
    threshold: 0.12,
    rootMargin: "0px 0px -40px 0px",
  }
);

document.querySelectorAll(".animate-on-scroll").forEach((el) => {
  observer.observe(el);
});
