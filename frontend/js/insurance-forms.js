(function () {
  'use strict';

  document.querySelectorAll('[data-insurance-registration], [data-insurance-dashboard]').forEach(function (form) {
    var toggle = form.querySelector('input[name$="has_insurance"]');
    var fields = form.querySelector('[data-insurance-fields]');
    var help = form.querySelector('[data-insurance-help]');
    if (!toggle || !fields) return;

    function update() {
      fields.hidden = !toggle.checked;
      if (help) help.hidden = !toggle.checked;
    }

    toggle.addEventListener('change', update);
    update();
  });
})();
