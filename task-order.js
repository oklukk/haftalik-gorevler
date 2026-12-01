// Display grouping never rewrites the persistent manual sequence.
export function dailyOrder(tasks) {
  return [...tasks.filter(task => !task.completed), ...tasks.filter(task => task.completed)];
}

// Refill only this date/group's existing slots; every other record stays in place.
export function moveInGroup(tasks, sourceId, targetId, after = false, sequence = tasks) {
  const source = tasks.find(task => task.id === sourceId);
  const target = tasks.find(task => task.id === targetId);
  if (!source || !target || sourceId === targetId || source.date !== target.date || source.completed !== target.completed) return tasks;
  const matches = task => task.date === source.date && task.completed === source.completed;
  const group = sequence.filter(matches);
  const previous = [...group];
  group.splice(group.findIndex(task => task.id === sourceId), 1);
  group.splice(group.findIndex(task => task.id === targetId) + Number(after), 0, source);
  if (group.every((task, index) => task.id === previous[index].id)) return tasks;
  let index = 0;
  const next = tasks.map(task => matches(task) ? group[index++] : task);
  return next.every((task, slot) => task === tasks[slot]) ? tasks : next;
}

// Foreground view only. No storage, timestamps or task copies are persisted.
export function createSessionOrder() {
  const days = new Map();
  function sync(tasks) {
    const known = new Map(tasks.map(task => [task.id, task]));
    const byDate = new Map();
    for (const task of tasks) { if (!byDate.has(task.date)) byDate.set(task.date, []); byDate.get(task.date).push(task); }
    for (const [date, ids] of days) {
      const next = ids.filter(id => known.get(id)?.date === date);
      const present = new Set(next);
      for (const task of dailyOrder((byDate.get(date) ?? []).filter(task => !present.has(task.id)))) {
        let slot = -1;
        for (let index = 0; index < next.length; index++) if (known.get(next[index]).completed === task.completed) slot = index;
        next.splice(slot < 0 ? (task.completed ? next.length : 0) : slot + 1, 0, task.id);
      }
      if (next.length) days.set(date, next); else days.delete(date);
    }
  }
  function order(tasks, date) {
    if (!days.has(date)) days.set(date, dailyOrder(tasks.filter(task => task.date === date)).map(task => task.id));
    const known = new Map(tasks.map(task => [task.id, task]));
    return days.get(date).map(id => known.get(id)).filter(Boolean);
  }
  return {
    sync, order, clear: () => days.clear(),
    move: (tasks, id, target, after) => {
      const source = tasks.find(task => task.id === id);
      return source ? moveInGroup(tasks, id, target, after, order(tasks, source.date)) : tasks;
    },
    acceptMove(tasks, id) {
      const source = tasks.find(task => task.id === id);
      if (!source) return;
      const group = tasks.filter(task => task.date === source.date && task.completed === source.completed);
      let index = 0;
      days.set(source.date, order(tasks, source.date).map(task => task.completed === source.completed ? group[index++].id : task.id));
    }
  };
}
