import { useEffect, useRef, useState } from 'react';
import { isLocalOnly, requestMessage, visitLink, whatsAppLink } from '../lib/request.js';
import { useAttempt } from './useAttempt.js';

/** The private link for one patient: creating it, and sending it on WhatsApp.
 *  For a patient who was just added (`isNew`) it is created without being asked for. */
export function useLocationRequest({ appointment, isNew, hospital, publicUrl, api }) {
  const { id, phone, invite } = appointment;
  const [request, setRequest] = useState(null);
  const [opened, setOpened] = useState(false); // WhatsApp, with the current link
  const [copied, setCopied] = useState(false);
  const { busy, problem, attempt } = useAttempt();

  // Built when shown, so it follows the public address if that changes.
  const linkFor = (token) => visitLink(token, publicUrl);
  const messageFor = (token) => requestMessage(appointment, hospital, linkFor(token));
  const reachable = !isLocalOnly(linkFor(''));

  const create = () => attempt(async () => {
    setCopied(false);
    setOpened(false);
    setRequest(await api.requestLocation(id));
  });

  // Once only: every new link stops the one before it, which may have been sent already.
  const prepared = useRef(false);
  const prepare = isNew && reachable && Boolean(phone) && !invite && !request;
  useEffect(() => {
    if (!prepare || prepared.current) return;
    prepared.current = true;
    create();
  });

  // The tab must open during the click itself, or the browser blocks it as a pop-up.
  function sendOnWhatsApp() {
    const tab = window.open('', '_blank');
    attempt(async () => {
      try {
        const created = await api.requestLocation(id);
        setCopied(false);
        setOpened(Boolean(tab));
        setRequest(created);
        if (!tab) throw new Error('Your browser blocked the new tab. Press Send on WhatsApp below.');
        tab.opener = null;
        tab.location.replace(whatsAppLink(created.phone, messageFor(created.token)));
      } catch (error) {
        tab?.close();
        throw error;
      }
    });
  }

  const copy = () => attempt(async () => {
    await navigator.clipboard.writeText(messageFor(request.token));
    setCopied(true);
  });

  return {
    busy, problem, reachable, opened, copied, create, sendOnWhatsApp, copy,
    ready: request && {
      phone: request.phone, link: linkFor(request.token), message: messageFor(request.token),
    },
    markOpened: () => setOpened(true),
    forget: () => setRequest(null),
  };
}
