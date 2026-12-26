for (const mark of document.querySelectorAll(".mark")) {
  const note = document.querySelector(mark.hash);
  mark.addEventListener("click", (event) => {
    event.preventDefault();
    mark.after(note);
    mark.ariaExpanded = note.classList.toggle("open");
  });
}
