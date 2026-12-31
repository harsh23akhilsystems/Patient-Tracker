import { useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { useLocationSharing } from '../hooks/useLocationSharing.js';
import ConsentForm from './ConsentForm.jsx';
import SharingStatus from './SharingStatus.jsx';

/** Asks for consent, or shows what is being shared once it was given. */
export default function SharingPanel({ appointment, onUpdate, now, client, onDecline }) {
  const [config, setConfig] = useState(null);
  const { phase, mode, problem, start, stop } = useLocationSharing(appointment, onUpdate, client);
  const sessionActive = appointment.tracking.state !== 'not_sharing';

  useEffect(() => {
    const controller = new AbortController();
    api.config(controller.signal).then(setConfig, () => {});
    return () => controller.abort();
  }, []);

  if (phase === 'sharing' || (phase === 'idle' && sessionActive)) {
    return (
      <SharingStatus appointment={appointment} now={now} mode={mode} paused={phase === 'idle'}
        problem={problem} onResume={() => start('device')} onStop={stop} />
    );
  }
  return (
    <ConsentForm appointment={appointment} config={config} starting={phase === 'starting'}
      problem={problem} onStart={start} onCancel={stop} onDecline={onDecline} />
  );
}
