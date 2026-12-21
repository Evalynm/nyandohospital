(function () {
  'use strict';

  var form = document.querySelector('form[data-availability-url]');
  if (!form) return;

  var department = form.querySelector('[name="department"]');
  var doctor = form.querySelector('[name="doctor"]');
  var date = form.querySelector('[name="preferred_date"]');
  var time = form.querySelector('[name="preferred_time"]');
  var message = form.querySelector('[data-availability-message]');
  var requestNumber = 0;

  function setMessage(text) {
    message.textContent = text;
  }

  function resetTimes(text) {
    time.replaceChildren(new Option(text, ''));
    time.disabled = true;
  }

  function updateDoctors() {
    Array.prototype.forEach.call(doctor.options, function (option) {
      if (!option.value) return;
      option.hidden = option.dataset.department !== department.value;
    });
    if (doctor.selectedOptions.length && doctor.selectedOptions[0].hidden) doctor.value = '';
  }

  async function loadTimes() {
    var currentRequest = ++requestNumber;
    if (!department.value || !date.value) {
      resetTimes('Choose a department and date first');
      setMessage('Available appointment times will appear here.');
      return;
    }

    resetTimes('Loading available times…');
    setMessage('Checking availability…');
    var params = new URLSearchParams({ department_id: department.value, date: date.value });
    if (doctor.value) params.set('doctor_id', doctor.value);

    try {
      var response = await fetch(form.dataset.availabilityUrl + '?' + params.toString(), {
        headers: { Accept: 'application/json' }
      });
      var result = await response.json();
      if (currentRequest !== requestNumber) return;
      if (!response.ok) throw new Error(result.error || 'Unable to check appointment availability.');

      if (!result.times || !result.times.length) {
        resetTimes('No times available');
        setMessage('No appointment times are available for this selection. Try another date or doctor.');
        return;
      }

      time.replaceChildren(new Option('Select an available time', ''));
      result.times.forEach(function (slot) {
        time.add(new Option(slot, slot));
      });
      time.disabled = false;
      setMessage(result.times.length + ' available time' + (result.times.length === 1 ? '' : 's') + '.');
    } catch (error) {
      if (currentRequest !== requestNumber) return;
      resetTimes('Times unavailable');
      setMessage(error.message || 'Unable to check availability. Please try again.');
    }
  }

  department.addEventListener('change', function () {
    updateDoctors();
    loadTimes();
  });
  doctor.addEventListener('change', loadTimes);
  date.addEventListener('change', loadTimes);
  updateDoctors();
})();
