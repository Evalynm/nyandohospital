document.addEventListener('DOMContentLoaded', function () {
  var menuButton = document.querySelector('.menu-toggle');
  var navigation = document.querySelector('.nav');
  var doctorList = document.getElementById('doctor-list');
  var previousButton = document.querySelector('.doctor-prev');
  var nextButton = document.querySelector('.doctor-next');
  var dateField = document.querySelector('input[name="preferred_date"]');

  if (menuButton && navigation) {
    menuButton.addEventListener('click', function () {
      var isOpen = navigation.classList.toggle('open');
      menuButton.setAttribute('aria-expanded', String(isOpen));
      menuButton.setAttribute('aria-label', isOpen ? 'Close menu' : 'Open menu');
    });
    navigation.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () {
        navigation.classList.remove('open');
        menuButton.setAttribute('aria-expanded', 'false');
        menuButton.setAttribute('aria-label', 'Open menu');
      });
    });
  }

  if (doctorList && previousButton && nextButton) {
    previousButton.addEventListener('click', function () {
      doctorList.scrollBy({ left: -doctorList.clientWidth * 0.7, behavior: 'smooth' });
    });
    nextButton.addEventListener('click', function () {
      doctorList.scrollBy({ left: doctorList.clientWidth * 0.7, behavior: 'smooth' });
    });
  }

  if (dateField) {
    var today = new Date();
    var localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    dateField.min = localDate;
  }

  var counters = document.querySelectorAll('[data-count-up]');
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function countUp(element) {
    if (element.dataset.countStarted) return;
    element.dataset.countStarted = 'true';
    var target = Number(element.dataset.countUp);
    if (!Number.isFinite(target) || target < 0) return;
    if (reduceMotion) {
      element.textContent = String(target);
      return;
    }

    var duration = 1200;
    var startTime = null;
    function step(timestamp) {
      if (startTime === null) startTime = timestamp;
      var progress = Math.min((timestamp - startTime) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = String(Math.round(target * eased));
      if (progress < 1) window.requestAnimationFrame(step);
    }
    element.textContent = '0';
    window.requestAnimationFrame(step);
  }

  if ('IntersectionObserver' in window) {
    var counterObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.querySelectorAll('[data-count-up]').forEach(countUp);
          counterObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.35 });
    document.querySelectorAll('.about-showcase-stats').forEach(function (stats) {
      stats.querySelectorAll('[data-count-up]').forEach(function (counter) {
        if (!reduceMotion) counter.textContent = '0';
      });
      counterObserver.observe(stats);
    });
  } else {
    counters.forEach(countUp);
  }
});
