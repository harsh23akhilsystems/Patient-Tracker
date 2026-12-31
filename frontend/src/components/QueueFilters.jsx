import { FILTERS } from '../lib/queue.js';

/** Which patients to show, and in what order. */
export default function QueueFilters({
  appointments, filter, order, layout, onFilter, onOrder, onLayout,
}) {
  return (
    <div className="filters">
      <div className="chips" role="group" aria-label="Show patients">
        {FILTERS.map(({ key, label, test }) => (
          <button key={key} type="button" className={`chip chip-${key}`} aria-pressed={key === filter}
            onClick={() => onFilter(key)}>
            {label} <b>{appointments.filter(test).length}</b>
          </button>
        ))}
      </div>
      <p className="filters-help">
        Actual no. is by appointment, New no. is by arrival. Each doctor has their own numbers.
      </p>
      <div className="chips" role="group" aria-label="View">
        {[['table', 'Table'], ['timeline', 'Timeline']].map(([key, label]) => (
          <button key={key} type="button" className="chip" aria-pressed={key === layout}
            onClick={() => onLayout(key)}>
            {label}
          </button>
        ))}
      </div>
      <div className="queue-order">
        <label htmlFor="queue-order">Order</label>
        <select id="queue-order" value={order} onChange={(e) => onOrder(e.target.value)}>
          <option value="new">New no. (by arrival)</option>
          <option value="actual">Actual no. (by appointment)</option>
        </select>
      </div>
    </div>
  );
}
