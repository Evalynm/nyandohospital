(function () {
  'use strict';
  var root = document.querySelector('[data-chat-root]');
  if (!root) return;

  var launcher = root.querySelector('.nh-chat-launcher');
  var panel = root.querySelector('.nh-chat-panel');
  var messages = root.querySelector('.nh-chat-messages');
  var form = root.querySelector('.nh-chat-form');
  var input = root.querySelector('#nh-chat-input');
  var suggestions = root.querySelector('.nh-chat-suggestions');
  var historyKey = 'nyando-chat-history-v1';
  var booking = null;
  var history = [];
  var csrfInput = form.querySelector('[name=csrfmiddlewaretoken]');

  try { history = JSON.parse(sessionStorage.getItem(historyKey) || '[]'); } catch (_) { history = []; }

  function saveHistory() {
    try { sessionStorage.setItem(historyKey, JSON.stringify(history.slice(-30))); } catch (_) { /* Storage may be disabled. */ }
  }

  function scrollToBottom() { messages.scrollTop = messages.scrollHeight; }

  function addMessage(kind, text, persist) {
    var article = document.createElement('article');
    article.className = 'nh-message nh-message-' + kind;
    var card = document.createElement('div');
    if (kind === 'assistant') {
      var avatar = document.createElement('img');
      avatar.src = '/static/images/chatbot-doctor-icon.jpg?v=1';
      avatar.alt = '';
      article.appendChild(avatar);
      var title = document.createElement('strong');
      title.textContent = 'Nyando Assistant';
      card.appendChild(title);
    }
    var paragraph = document.createElement('p');
    paragraph.textContent = text;
    card.appendChild(paragraph);
    article.appendChild(card);
    messages.appendChild(article);
    if (persist !== false) {
      history.push({ kind: kind, text: text });
      saveHistory();
    }
    scrollToBottom();
    return card;
  }

  function renderHistory() {
    history.forEach(function (item) {
      var previous = history;
      history = [];
      addMessage(item.kind, item.text, false);
      history = previous;
    });
  }
  renderHistory();

  function setOpen(open) {
    root.classList.toggle('is-open', open);
    root.classList.remove('is-minimized');
    launcher.setAttribute('aria-expanded', String(open));
    panel.setAttribute('aria-hidden', String(!open));
    if (open) { input.focus(); scrollToBottom(); }
  }

  launcher.addEventListener('click', function () { setOpen(true); });
  root.querySelector('.nh-chat-close').addEventListener('click', function () { setOpen(false); });
  root.querySelector('.nh-chat-minimize').addEventListener('click', function () {
    root.classList.toggle('is-minimized');
    if (!root.classList.contains('is-minimized')) input.focus();
  });

  function typingCard() {
    var card = addMessage('assistant', '', false);
    var p = card.querySelector('p');
    p.innerHTML = '<span class="nh-chat-typing" aria-label="Assistant is typing"><i></i><i></i><i></i></span>';
    return card.parentElement;
  }

  async function postJson(url, data) {
    var response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfInput.value },
      credentials: 'same-origin',
      body: JSON.stringify(data)
    });
    var result = await response.json();
    if (!response.ok) throw new Error(typeof result.error === 'string' ? result.error : 'Please check the details and try again.');
    return result;
  }

  async function askAssistant(text) {
    var loading = typingCard();
    try {
      var result = await postJson('/api/chat/message/', { message: text });
      loading.remove();
      addMessage('assistant', result.reply || 'I could not prepare a response just now.', true);
    } catch (error) {
      loading.remove();
      addMessage('assistant', error.message || 'The assistant is unavailable right now. Please try again.', true);
    }
  }

  function addOptions(options, callback) {
    var container = document.createElement('div');
    container.className = 'nh-chat-options';
    options.forEach(function (option) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'nh-chat-option';
      button.textContent = option.label;
      button.addEventListener('click', function () {
        container.remove();
        callback(option);
      });
      container.appendChild(button);
    });
    messages.appendChild(container);
    scrollToBottom();
  }

  function addDatePicker() {
    var container = document.createElement('div');
    container.className = 'nh-chat-date';
    var dateField = document.createElement('input');
    dateField.type = 'date';
    dateField.min = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    var button = document.createElement('button');
    button.type = 'button';
    button.textContent = 'Check times';
    button.addEventListener('click', function () {
      if (!dateField.value) { dateField.focus(); return; }
      container.remove();
      continueBooking(dateField.value, true);
    });
    container.appendChild(dateField);
    container.appendChild(button);
    messages.appendChild(container);
    scrollToBottom();
  }

  async function beginBooking() {
    if (root.dataset.patientAuthenticated !== 'true') {
      addMessage('assistant', 'Sign in to your patient account before booking so the appointment is saved privately to your dashboard.', false);
      addOptions([{ label: 'Sign in to book', id: 'sign-in' }], function () {
        window.location.href = '/portal/login/?next=/portal/patient/appointments/new/';
      });
      return;
    }
    booking = { stage: 'department', data: {
      full_name: root.dataset.patientName || '',
      phone: root.dataset.patientPhone || '',
      email: root.dataset.patientEmail || ''
    } };
    await showDepartments();
  }

  async function showDepartments() {
    addMessage('assistant', 'Choose a department:', false);
    try {
      var result = await fetch('/api/chat/booking/options/', { credentials: 'same-origin' }).then(function (r) { return r.json(); });
      booking.departments = result.departments || [];
      booking.doctors = result.doctors || [];
      booking.insuranceProviders = result.insurance_providers || [];
      if (!booking.departments.length) throw new Error('No active departments are listed at the moment.');
      addOptions(booking.departments.map(function (d) { return { id: d.id, label: d.name }; }), function (department) {
        booking.data.department_id = department.id;
        booking.data.department_name = department.label;
        addMessage('user', department.label, false);
      var doctors = booking.doctors.filter(function (doctor) { return doctor.department_id === department.id; });
        booking.stage = 'doctor';
        addMessage('assistant', doctors.length ? 'Choose a clinician, or request the next available clinician:' : 'No clinicians are currently listed for this department. You can still send a department appointment request for the hospital team to confirm:', false);
        var doctorOptions = doctors.map(function (d) { return { id: d.id, label: d.name + ' · ' + d.specialty }; });
        doctorOptions.push({ id: null, label: 'No preference — department request' });
        addOptions(doctorOptions, function (doctor) {
          booking.data.doctor_id = doctor.id;
          booking.data.doctor_name = doctor.id ? doctor.label : 'No preference (department request)';
          addMessage('user', doctor.label, false);
          booking.stage = 'date';
          addMessage('assistant', 'Choose a preferred weekday. I will check the live schedule in Nairobi time.', false);
          addDatePicker();
        });
      });
    } catch (error) {
      addMessage('assistant', error.message || 'I could not load the current department list. Please try again.', false);
      booking = null;
    }
  }

  function confirmBooking() {
    booking.stage = 'confirm';
    var details = booking.data;
    var insurance = details.insurance_provider_name || 'Self-pay / not using insurance';
    addMessage('assistant', 'Please review your appointment request. Name: ' + details.full_name + '. Phone: ' + details.phone + '. Department: ' + details.department_name + '. Clinician: ' + details.doctor_name + '. Date: ' + details.preferred_date + ' at ' + details.preferred_time + '. Insurance: ' + insurance + '. Submit this request?', false);
    addOptions([{ id: 'confirm', label: 'Submit request' }, { id: 'cancel', label: 'Cancel' }], async function (choice) {
      if (choice.id === 'cancel') {
        booking = null;
        addMessage('assistant', 'The appointment request was cancelled. You can start again whenever you are ready.', false);
        return;
      }
      var loading = typingCard();
      try {
        var payload = Object.assign({}, details);
        delete payload.insurance_provider_name;
        var result = await postJson('/api/chat/booking/', payload);
        loading.remove();
        booking = null;
        addMessage('assistant', result.message, true);
      } catch (error) {
        loading.remove();
        if (error.message && error.message.indexOf('just booked') !== -1) {
          booking.stage = 'date';
          addMessage('assistant', 'That time was taken while we were completing the request. Please choose a new date and time.', false);
          addDatePicker();
        } else {
          addMessage('assistant', error.message || 'I could not submit the request. Please try again.', false);
        }
      }
    });
  }

  async function continueBooking(value, fromPicker) {
    if (!booking) return;
    if (booking.stage === 'name') {
      var name = value.trim();
      if (name.length < 3) { addMessage('assistant', 'Please enter your full name.', false); return; }
      booking.data.full_name = name;
      addMessage('user', 'Name received', false);
      booking.stage = 'phone';
      addMessage('assistant', 'What phone number should the hospital use to follow up?', false);
      return;
    }
    if (booking.stage === 'phone') {
      var phone = value.trim();
      if (!/^[+\d][\d\s()\-]{6,29}$/.test(phone)) { addMessage('assistant', 'Please enter a valid phone number, including the country code if needed.', false); return; }
      booking.data.phone = phone;
      addMessage('user', 'Phone number received', false);
      booking.stage = 'email';
      addMessage('assistant', 'Email address? You can type “skip” if you prefer not to share one.', false);
      return;
    }
    if (booking.stage === 'email') {
      var email = value.trim();
      if (email.toLowerCase() !== 'skip' && email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { addMessage('assistant', 'That email does not look valid. Enter it again, or type “skip”.', false); return; }
      booking.data.email = email.toLowerCase() === 'skip' ? '' : email;
      addMessage('user', email ? 'Email received' : 'Email skipped', false);
      booking.stage = 'department';
      await showDepartments();
      return;
    }
    if (booking.stage === 'date') {
      var dateValue = fromPicker ? value : value.trim();
      if (!/^\d{4}-\d{2}-\d{2}$/.test(dateValue)) { addMessage('assistant', 'Please choose a date using the calendar.', false); addDatePicker(); return; }
      var day = new Date(dateValue + 'T12:00:00').getDay();
      if (day === 0 || day === 6) { addMessage('assistant', 'Appointments are available Monday to Friday. Please choose a weekday.', false); addDatePicker(); return; }
      booking.data.preferred_date = dateValue;
      addMessage('user', 'Date selected', false);
      try {
        var qs = new URLSearchParams({ department_id: booking.data.department_id, date: dateValue });
        if (booking.data.doctor_id) qs.set('doctor_id', booking.data.doctor_id);
        var availability = await fetch('/api/chat/booking/availability/?' + qs.toString(), { credentials: 'same-origin' }).then(function (r) { return r.json(); });
        if (!availability.times || !availability.times.length) {
          addMessage('assistant', 'There are no open times on that weekday. Please choose another date.', false);
          addDatePicker();
          return;
        }
        booking.stage = 'time';
        addMessage('assistant', 'Available times (Africa/Nairobi):', false);
        addOptions(availability.times.map(function (time) { return { id: time, label: new Date('2000-01-01T' + time).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) }; }), function (slot) {
          booking.data.preferred_time = slot.id;
          addMessage('user', slot.label, false);
          booking.stage = 'reason';
          addMessage('assistant', 'Would you like to add a short reason for the visit? Type it now, or type “skip”.', false);
          input.focus();
        });
      } catch (_) {
        addMessage('assistant', 'I could not check the schedule right now. Please try choosing the date again.', false);
        addDatePicker();
      }
      return;
    }
    if (booking.stage === 'reason') {
      var reason = value.trim();
      booking.data.reason = reason.toLowerCase() === 'skip' ? '' : reason.slice(0, 240);
      addMessage('user', booking.data.reason ? 'Reason received' : 'No reason added', false);
      if (booking.insuranceProviders && booking.insuranceProviders.length) {
        booking.stage = 'insurance';
        addMessage('assistant', 'Which accepted insurance provider would you like to use for this appointment?', false);
        addOptions([{ id: null, label: 'Self-pay / not using insurance' }].concat(booking.insuranceProviders.map(function (item) {
          return { id: item.id, label: item.name };
        })), function (choice) {
          if (choice.id) {
            booking.data.insurance_provider_id = choice.id;
            booking.data.insurance_provider_name = choice.label;
          }
          addMessage('user', choice.label, false);
          confirmBooking();
        });
      } else {
        confirmBooking();
      }
      return;
    }
  }

  suggestions.addEventListener('click', function (event) {
    var prompt = event.target.getAttribute('data-prompt');
    if (prompt) { addMessage('user', prompt, true); askAssistant(prompt); }
    if (event.target.hasAttribute('data-booking-start')) beginBooking();
  });

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var text = input.value.trim();
    if (!text) return;
    input.value = '';
    if (booking) { continueBooking(text, false); return; }
    if (/\b(book|schedule|make)\b.*\b(appointment|visit)\b/i.test(text)) { addMessage('user', text, true); beginBooking(); return; }
    addMessage('user', text, true);
    askAssistant(text);
  });
})();
