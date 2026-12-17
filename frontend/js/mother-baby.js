document.addEventListener('DOMContentLoaded', () => {
  const today = new Date();
  const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
    .toISOString().slice(0, 10);
  document.querySelectorAll('.mb-form input[type="date"]').forEach((input) => {
    if (input.name === 'mother_date_of_birth') input.max = localToday;
    else input.min = localToday;
  });

  const sections = document.querySelectorAll('.mb-service-card, .mb-learning-inner, .mb-faq-list details, .mb-form-card');
  if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  sections.forEach((section) => section.classList.add('mb-reveal'));
  const observer = new IntersectionObserver((entries, currentObserver) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('is-visible');
      currentObserver.unobserve(entry.target);
    });
  }, { threshold: 0.12 });
  sections.forEach((section) => observer.observe(section));
});
