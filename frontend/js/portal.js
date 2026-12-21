(function () {
  'use strict';
  var tabs = document.querySelectorAll('[data-account-tab]');
  var panels = document.querySelectorAll('[data-account-panel]');
  tabs.forEach(function (tab) {
    tab.addEventListener('click', function () {
      var selected = tab.getAttribute('data-account-tab');
      tabs.forEach(function (item) {
        item.setAttribute('aria-selected', String(item === tab));
      });
      panels.forEach(function (panel) {
        panel.classList.toggle('hidden', panel.getAttribute('data-account-panel') !== selected);
      });
    });
  });

  var today = new Date();
  var localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  document.querySelectorAll('input[type=\"date\"]').forEach(function (field) {
    if (field.name === 'date_of_birth' || field.name.endsWith('-date_of_birth')) field.max = localDate;
    else if (!field.min) field.min = localDate;
  });

  var department = document.querySelector('select[name=\"department\"]');
  var doctor = document.querySelector('select[name=\"doctor\"]');
  if (department && doctor) {
    department.addEventListener('change', function () {
      var departmentName = department.selectedOptions.length ? department.selectedOptions[0].textContent : '';
      Array.prototype.forEach.call(doctor.options, function (option) {
        if (!option.value) return;
        option.hidden = !option.textContent.endsWith(' · ' + departmentName);
      });
      if (doctor.selectedOptions.length && doctor.selectedOptions[0].hidden) doctor.value = '';
    });
  }
})();
