import { CLASSIFICATION, STATUS } from '../lib/format.js';

const TONE = { checked_in: 'arrived', completed: 'on_time' };

/** Live classification while a visit is pending; the visit status otherwise. */
export default function StatusBadge({ classification, status }) {
  const live = classification && status === 'scheduled';
  const tone = live ? classification : TONE[status] ?? 'unknown';
  return (
    <span className={`badge tone-${tone}`}>
      {live ? CLASSIFICATION[classification] : STATUS[status]}
    </span>
  );
}
