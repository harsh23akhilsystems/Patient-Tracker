import ArrivalsBoard from './ArrivalsBoard.jsx';
import HospitalTable from './HospitalTable.jsx';
import PatientDetail from './PatientDetail.jsx';
import QueueFilters from './QueueFilters.jsx';
import QueueList from './QueueList.jsx';
import SelectionBar from './SelectionBar.jsx';

/** Everything beside the map: filters, the open patient and the queue itself. */
export default function QueueSide({ view, actions, data, api, onDashboard, now, showDoctor }) {
  const { everyone, shown, selected, marked, confirming } = view;
  if (!everyone.length) {
    return (
      <p className="empty">No appointments in the next 18 hours. Press Add patient to create one.</p>
    );
  }

  async function deleteConfirmed() {
    await actions.remove(confirming.map((a) => a.id));
    view.cancelDelete();
  }

  const rows = {
    appointments: shown,
    suggestedId: data.advice?.action === 'see_next' ? data.advice.appointment_id : null,
    showDoctor,
    now,
    marked,
    onToggle: view.toggleMark,
  };
  return (
    <>
      <QueueFilters appointments={everyone} filter={view.filter} order={view.order}
        onFilter={view.filterBy} onOrder={view.orderBy} layout={view.layout} onLayout={view.showAs} />
      {(shown.length > 0 || confirming.length > 0) && (
        <SelectionBar appointments={shown} everyone={everyone} marked={marked} confirming={confirming}
          busy={actions.busy} onMark={view.mark} onAsk={view.askDelete}
          onDelete={deleteConfirmed} onCancel={view.cancelDelete} />
      )}
      {selected && (
        <PatientDetail appointment={selected} isNew={view.selectedIsNew} hospital={data.hospital} publicUrl={data.public_url}
          api={api} actions={actions} onDashboard={onDashboard} now={now} showDoctor={showDoctor}
          onDelete={() => view.askDelete([selected.id])} onClose={view.closeSelected} />
      )}
      {shown.length > 0 ? (
        <div onPointerEnter={view.holdRows} onPointerLeave={view.releaseRows}>
          {selected
            ? <QueueList {...rows} selectedId={selected.id} onSelect={view.toggleSelected} />
            : view.layout === 'table'
              ? <HospitalTable {...rows} hospital={data.hospital} radius={data.arrival_radius_m} onSelect={view.select} />
              : <ArrivalsBoard {...rows} actions={actions} onSelect={view.select} />}
        </div>
      ) : (
        <p className="empty">
          No patients match this filter.{' '}
          <button type="button" className="button" onClick={() => view.filterBy('all')}>Show all</button>
        </p>
      )}
    </>
  );
}
