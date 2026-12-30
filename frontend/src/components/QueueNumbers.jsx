/** The number by appointment, and the new one when arrivals changed the order. */
export default function QueueNumbers({ queue }) {
  const { number, new_number: next } = queue;
  return (
    <span className="numbers">
      <span>Actual {number}</span>
      {next != null && next !== number && <strong>New {next}</strong>}
    </span>
  );
}
