const nav = document.querySelector("nav");
const bar = document.querySelector("nav + button");
const observer = new IntersectionObserver(
  (entries) => {
    for (const { target, isIntersecting } of entries) {
      const link = nav.querySelector(`[href="#${target.querySelector(".page span").id}"]`);
      if (!link) continue;
      link.ariaCurrent = isIntersecting ? "true" : null;
      if (isIntersecting) bar.replaceChildren(link.querySelector("span").textContent);
    }
    bar.hidden = !reveal();
  },
  { rootMargin: "-30% 0% -70%" },
);

function reveal() {
  const link = nav.querySelector("[aria-current]");
  link?.scrollIntoView({ block: "nearest" });
  return link;
}

for (const section of document.querySelectorAll("main > section")) observer.observe(section);
nav.addEventListener("toggle", reveal);
nav.addEventListener("click", () => nav.hidePopover());
