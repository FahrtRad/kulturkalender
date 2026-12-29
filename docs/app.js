const state = {
  events: [],
};

const elements = {
  search: document.querySelector('#search'),
  organizer: document.querySelector('#organizer'),
  organizerOptions: document.querySelector('#organizer-options'),
  region: document.querySelector('#region'),
  category: document.querySelector('#category'),
  dateMode: document.querySelector('#date-mode'),
  dayField: document.querySelector('#day-field'),
  monthField: document.querySelector('#month-field'),
  quarterYearField: document.querySelector('#quarter-year-field'),
  quarterField: document.querySelector('#quarter-field'),
  date: document.querySelector('#date'),
  month: document.querySelector('#month'),
  quarterYear: document.querySelector('#quarter-year'),
  quarter: document.querySelector('#quarter'),
  clearDate: document.querySelector('#clear-date'),
  status: document.querySelector('#status'),
  events: document.querySelector('#events'),
};

function formatDate(isoDate) {
  const value = new Date(`${isoDate}T12:00:00`);
  return new Intl.DateTimeFormat('de-DE', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(value);
}

function formatUpdated(value) {
  if (!value) {
    return 'noch nicht aktualisiert';
  }
  return new Intl.DateTimeFormat('de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

function addOption(select, value) {
  const option = document.createElement('option');
  option.value = value;
  option.textContent = value;
  select.append(option);
}

function normalizeSearchText(value) {
  return String(value || '')
    .toLocaleLowerCase('de')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/ß/g, 'ss')
    .replace(/[^a-z0-9]/g, '');
}

function populateFilters() {
  const regions = [...new Set(state.events.map((event) => event.region).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de'));
  const categories = [...new Set(state.events.map((event) => event.category).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de'));
  const organizers = [...new Set(state.events.map((event) => event.organizer || event.location).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de'));
  regions.forEach((region) => addOption(elements.region, region));
  categories.forEach((category) => addOption(elements.category, category));
  organizers.forEach((organizer) => addOption(elements.organizerOptions, organizer));
}

function toISODate(value) {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`;
}

function toISOMonth(value) {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}`;
}

function getSelectedPeriod() {
  const mode = elements.dateMode.value;
  if (mode === 'month') {
    const selectedMonth = elements.month.value;
    if (!/^\d{4}-\d{2}$/.test(selectedMonth)) {
      return null;
    }
    const [year, month] = selectedMonth.split('-').map(Number);
    if (month < 1 || month > 12) {
      return null;
    }
    return {
      start: toISODate(new Date(year, month - 1, 1, 12)),
      end: toISODate(new Date(year, month, 0, 12)),
    };
  }
  if (mode === 'quarter') {
    const year = Number(elements.quarterYear.value);
    const quarter = Number(elements.quarter.value);
    if (!Number.isInteger(year) || year < 1 || !Number.isInteger(quarter) || quarter < 1 || quarter > 4) {
      return null;
    }
    const quarterStartMonth = (quarter - 1) * 3;
    return {
      start: toISODate(new Date(year, quarterStartMonth, 1, 12)),
      end: toISODate(new Date(year, quarterStartMonth + 3, 0, 12)),
    };
  }
  const selectedDate = elements.date.value;
  return selectedDate ? { start: selectedDate, end: selectedDate } : null;
}

function updatePeriodControls() {
  const mode = elements.dateMode.value;
  elements.dayField.hidden = mode !== 'day';
  elements.monthField.hidden = mode !== 'month';
  elements.quarterYearField.hidden = mode !== 'quarter';
  elements.quarterField.hidden = mode !== 'quarter';
}

function setDefaultPeriodValue() {
  const now = new Date();
  const mode = elements.dateMode.value;
  if (mode === 'day' && !elements.date.value) {
    elements.date.value = toISODate(now);
  }
  if (mode === 'month' && !elements.month.value) {
    elements.month.value = toISOMonth(now);
  }
  if (mode === 'quarter') {
    if (!elements.quarterYear.value) {
      elements.quarterYear.value = String(now.getFullYear());
    }
    if (!elements.quarter.value) {
      elements.quarter.value = String(Math.floor(now.getMonth() / 3) + 1);
    }
  }
}

function filteredEvents(period = getSelectedPeriod()) {
  const query = elements.search.value.trim().toLocaleLowerCase('de');
  const organizerQuery = normalizeSearchText(elements.organizer.value);
  const region = elements.region.value;
  const category = elements.category.value;
  return state.events.filter((event) => {
    const matchesQuery = !query || `${event.title} ${event.location || ''}`.toLocaleLowerCase('de').includes(query);
    const organizerText = [event.organizer, event.location, event.source, event.url].filter(Boolean).join(' ');
    const matchesOrganizer = !organizerQuery || normalizeSearchText(organizerText).includes(organizerQuery);
    const matchesRegion = !region || event.region === region;
    const matchesCategory = !category || event.category === category;
    const eventEnd = event.end || event.start;
    const matchesDate = !period || (event.start <= period.end && eventEnd >= period.start);
    return matchesQuery && matchesOrganizer && matchesRegion && matchesCategory && matchesDate;
  });
}

function createEventCard(event) {
  const card = document.createElement('article');
  card.className = 'event-card';

  const time = document.createElement('div');
  time.className = 'event-time';
  time.textContent = event.time || 'Ganztägig';
  card.append(time);

  const body = document.createElement('div');
  body.className = 'event-body';

  if (event.image) {
    const image = document.createElement('img');
    image.className = 'event-image';
    image.src = event.image;
    image.alt = `Plakat: ${event.title}`;
    image.loading = 'lazy';
    image.decoding = 'async';
    image.addEventListener('error', () => image.remove());
    body.append(image);
  }

  const title = document.createElement('h3');
  title.textContent = event.title;
  body.append(title);

  if (event.location) {
    const location = document.createElement('p');
    location.textContent = event.location;
    body.append(location);
  }

  if (event.description) {
    const description = document.createElement('p');
    description.textContent = event.description;
    body.append(description);
  }

  const tags = document.createElement('div');
  tags.className = 'event-tags';
  [event.category, event.region].filter(Boolean).forEach((value) => {
    const tag = document.createElement('span');
    tag.textContent = value;
    tags.append(tag);
  });
  body.append(tags);

  const link = document.createElement('a');
  link.href = event.url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.textContent = 'Details beim Veranstalter';
  body.append(link);

  card.append(body);
  return card;
}

function render() {
  const period = getSelectedPeriod();
  const events = filteredEvents(period);
  elements.events.replaceChildren();
  elements.status.textContent = `${events.length} von ${state.events.length} Terminen · Stand ${formatUpdated(state.generatedAt)}`;

  if (!events.length) {
    const empty = document.createElement('p');
    empty.className = 'empty';
    empty.textContent = 'Keine Termine für diese Auswahl gefunden.';
    elements.events.append(empty);
    return;
  }

  const groups = new Map();
  events.forEach((event) => {
    const groupStart = period && event.start < period.start ? period.start : event.start;
    if (!groups.has(groupStart)) {
      groups.set(groupStart, []);
    }
    groups.get(groupStart).push(event);
  });

  [...groups.entries()].sort(([dateA], [dateB]) => dateA.localeCompare(dateB)).forEach(([isoDate, dayEvents]) => {
    const heading = document.createElement('h2');
    heading.className = 'date-group';
    heading.textContent = formatDate(isoDate);
    elements.events.append(heading);
    dayEvents
      .sort((a, b) => (a.time || '23:59').localeCompare(b.time || '23:59') || a.title.localeCompare(b.title, 'de'))
      .forEach((event) => elements.events.append(createEventCard(event)));
  });
}

async function loadEvents() {
  try {
    const response = await fetch('data/events.json', { cache: 'no-store' });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    state.events = Array.isArray(data.events) ? data.events : [];
    state.generatedAt = data.generated_at || null;
    populateFilters();
    render();
  } catch (error) {
    elements.status.textContent = `Termine konnten nicht geladen werden: ${error.message}`;
  }
}

[elements.search, elements.organizer, elements.region, elements.category, elements.date, elements.month, elements.quarterYear, elements.quarter].forEach((element) => {
  element.addEventListener(element === elements.search || element === elements.organizer ? 'input' : 'change', render);
});

elements.dateMode.addEventListener('change', () => {
  updatePeriodControls();
  setDefaultPeriodValue();
  render();
});

elements.clearDate.addEventListener('click', () => {
  [elements.date, elements.month, elements.quarterYear, elements.quarter].forEach((input) => {
    input.value = '';
  });
  render();
});

updatePeriodControls();
loadEvents();
