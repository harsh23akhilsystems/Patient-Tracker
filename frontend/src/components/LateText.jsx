import { lateText } from '../lib/wording.js';

/** When the patient came or how late they are; nothing if there is nothing to say. */
export default function LateText({ appointment }) {
  const text = lateText(appointment);
  if (!text) return null;
  return <span className={appointment.queue.is_late ? 'late-text' : undefined}>{text}</span>;
}
