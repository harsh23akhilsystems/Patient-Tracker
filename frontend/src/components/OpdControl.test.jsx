import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { expect, test } from 'vitest';
import OpdControl from './OpdControl.jsx';

function Harness() {
  const [status, setStatus] = useState('scheduled');
  const appointment = {
    id: 'a', patient_name: 'Asha', status, completed_at: null,
    allowed_statuses: status === 'scheduled' ? ['completed'] : [],
  };
  return (
    <OpdControl appointment={appointment} busy={false}
      onComplete={() => setStatus('completed')} onReopen={() => setStatus('scheduled')} />
  );
}

test('a double-click completes without undoing, and Undo then works', async () => {
  render(<Harness />);
  await userEvent.dblClick(screen.getByRole('button', { name: 'Mark OPD completed' }));
  const undo = screen.getByRole('button', { name: 'Undo' });
  expect(undo).toHaveFocus();
  await userEvent.setup().click(undo);
  expect(screen.getByRole('button', { name: 'Mark OPD completed' })).toBeInTheDocument();
});
