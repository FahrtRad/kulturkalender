const state = {
  events: [],
};

const elements = {
  search: document.querySelector('#search'),
  region: document.querySelector('#region'),
  category: document.querySelector('#category'),
  dateMode: document.querySelector('#date-mode'),
  date: document.querySelector('#date'),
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

function populateFilters() {
  const regions = [...new Set(state.events.map((event) => event.region).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de'));
  const categories = [...new Set(state.events.map((event) => event.category).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de'));
  regions.forEach((region) => addOption(elements.region, region));
  categories.forEach((category) => addOption(elements.category, category));
}

function toISODate(value) {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`;
}

function getSelectedPeriod() {
  const selectedDate = elements.date.value;
  if (!selectedDate) {
    return null;
  }
  const date = new Date(`${selectedDate}T12:00:00`);
  const mode = elements.dateMode.value;
  if (mode === 'month') {
    return {
      start: toISODate(new Date(date.getFullYear(), date.getMonth(), 1, 12)),
      end: toISODate(new Date(date.getFullYear(), date.getMonth() + 1, 0, 12)),
    };
  }
  if (mode === 'quarter') {
    const quarterStartMonth = Math.floor(date.getMonth() / 3) * 3;
    return {
      start: toISODate(new Date(date.getFullYear(), quarterStartMonth, 1, 12)),
      end: toISODate(new Date(date.getFullYear(), quarterStartMonth + 3, 0, 12)),
    };
  }
  return { start: selectedDate, end: selectedDate };
}

function filteredEvents() {
  const query = elements.search.value.trim().toLocaleLowerCase('de');
  const region = elements.region.value;
  const category = elements.category.value;
  const period = getSelectedPeriod();
  return state.events.filter((event) => {
    const matchesQuery = !query || `${event.title} ${event.location || ''}`.toLocaleLowerCase('de').includes(query);
    const matchesRegion = !region || event.region === region;
    const matchesCategory = !category || event.category === category;
    const eventEnd = event.end || event.start;
    const matchesDate = !period || (event.start <= period.end && eventEnd >= period.start);
    return matchesQuery && matchesRegion && matchesCategory && matchesDate;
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
  const events = filteredEvents();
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
    if (!groups.has(event.start)) {
      groups.set(event.start, []);
    }
    groups.get(event.start).push(event);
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

[elements.search, elements.region, elements.category, elements.dateMode, elements.date].forEach((element) => {
  element.addEventListener(element === elements.search ? 'input' : 'change', render);
});

elements.clearDate.addEventListener('click', () => {
  elements.date.value = '';
  render();
});

loadEvents();
