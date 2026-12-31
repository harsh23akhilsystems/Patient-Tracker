import { useEffect, useState } from 'react';
import { holdOrder, matches, orderQueue } from '../lib/queue.js';

/** What of the queue is on screen: filters, order, the open patient and the ticked ones. */
export function useQueueView(all) {
  const [doctor, setDoctor] = useState('');
  const [filter, setFilter] = useState('all');
  const [order, setOrder] = useState('new');
  const [layout, setLayout] = useState('table'); // 'table' | 'timeline'
  const [selectedId, setSelectedId] = useState(null);
  const [addedId, setAddedId] = useState(null); // just added, and open since then
  const [markedIds, setMarkedIds] = useState([]);
  const [confirmIds, setConfirmIds] = useState([]);
  const [heldIds, setHeldIds] = useState(null); // the order of the rows under the pointer
  const [closed, setClosed] = useState(null); // a new object each time, so focus returns each time

  // Closing the details removes the button that was pressed: go back to the patient's row.
  useEffect(() => {
    if (closed) document.getElementById(`row-${closed.id}`)?.focus();
  }, [closed]);

  const everyone = holdOrder(
    orderQueue(all.filter((a) => !doctor || a.doctor_name === doctor), order),
    heldIds,
  );
  const shown = everyone.filter(matches(filter));
  // An open patient stays open when a change moves them out of the filter.
  const selected = everyone.find((a) => a.id === selectedId);
  const visible = everyone.filter((a) => a === selected || shown.includes(a));
  // Only what is on screen can be deleted, whatever was ticked before.
  const marked = shown.filter((a) => markedIds.includes(a.id)).map((a) => a.id);
  const confirming = visible.filter((a) => confirmIds.includes(a.id));

  function startOver() {
    setHeldIds(null);
    setMarkedIds([]);
    setConfirmIds([]);
    open(null);
  }

  function open(id) {
    setAddedId(null);
    setSelectedId(id);
  }

  return {
    doctors: [...new Set(all.map((a) => a.doctor_name))].sort(),
    doctor,
    filter,
    order,
    layout,
    showAs: setLayout,
    everyone,
    shown,
    visible,
    selected,
    selectedIsNew: selectedId !== null && selectedId === addedId,
    marked,
    confirming,
    filterByDoctor(name) {
      setDoctor(name);
      startOver();
    },
    filterBy(key) {
      setFilter(key);
      startOver();
    },
    orderBy(key) {
      setHeldIds(null);
      setOrder(key);
    },
    /** Opens a patient who was just added, whatever was being filtered. */
    revealAdded(id) {
      setDoctor('');
      setFilter('all');
      startOver();
      setSelectedId(id);
      setAddedId(id);
    },
    select: open,
    toggleSelected: (id) => open(id === selectedId ? null : id),
    closeSelected() {
      setClosed({ id: selectedId });
      open(null);
    },
    mark: setMarkedIds,
    toggleMark(id) {
      setMarkedIds(marked.includes(id) ? marked.filter((i) => i !== id) : [...marked, id]);
      setConfirmIds([]); // the question was about the earlier choice
    },
    askDelete: setConfirmIds,
    cancelDelete: () => setConfirmIds([]),
    /** For a mouse only: a finger has no "over", and would leave the order stuck. */
    holdRows: (event) => event.pointerType === 'mouse' && setHeldIds(everyone.map((a) => a.id)),
    releaseRows: () => setHeldIds(null),
  };
}
