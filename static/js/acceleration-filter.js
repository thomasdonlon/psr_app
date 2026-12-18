const accelerationFilter = document.querySelector(".acceleration-filter");
if (accelerationFilter) {
  accelerationFilter.addEventListener("change", (event) => {
    if (["methods", "environment", "include_apparent", "display", "per_page"].includes(event.target.name)) {
      accelerationFilter.requestSubmit();
    }
  });
}
