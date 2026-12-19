(function () {
  const links = document.querySelectorAll(".email-link");
  links.forEach((link) => {
    const raw = atob(link.getAttribute("data-email") || "");
    const subject = link.getAttribute("data-subject");
    const address = raw.startsWith("mailto:") ? raw : "mailto:" + raw;
    let url;
    try {
      url = new URL(address);
    } catch (e) {
      return;
    }
    if (url.protocol !== "mailto:") {
      return;
    }
    if (subject) {
      url.searchParams.set("subject", subject);
    }
    link.href = url.toString();
  });
})();
