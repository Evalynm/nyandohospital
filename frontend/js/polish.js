(function () {
  'use strict';

  var motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (!('IntersectionObserver' in window) || motionPreference.matches) return;

  var targets = document.querySelectorAll(
    '.hero-copy, .hero-visual, main > section, .feature-card, .doctor-card, ' +
    '.gallery-card, .contact-page-card, .mb-service-card, .mb-learning-inner, ' +
    '.mb-form-card, .dashboard-panel, .stat-card, .auth-card, .page-appointment'
  );
  if (!targets.length) return;

  var observer = new IntersectionObserver(function (entries, activeObserver) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('ui-visible');
      activeObserver.unobserve(entry.target);
    });
  }, { threshold: 0.12, rootMargin: '0px 0px -24px 0px' });

  document.documentElement.classList.add('ui-motion-ready');
  targets.forEach(function (target) {
    target.classList.add('ui-reveal');
    observer.observe(target);
  });
})();
