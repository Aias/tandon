const lightbox = document.querySelector("dialog");

document.addEventListener("click", (event) => {
  const link = event.target.closest("figure > a");
  if (!link || event.metaKey || event.ctrlKey) return;
  event.preventDefault();
  const shown = link.firstChild;
  const picture = new Image(shown.getAttribute("width"), shown.getAttribute("height"));
  picture.alt = shown.alt;
  picture.src = shown.currentSrc;
  picture.addEventListener("load", () => (picture.src = link.href), { once: true });
  lightbox.replaceChildren(picture);
  lightbox.showModal();
});
lightbox.addEventListener("click", () => lightbox.close());
