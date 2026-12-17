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
});
