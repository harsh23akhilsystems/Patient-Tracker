import { formatTime } from './format.js';

// The token sits after "#", which browsers never send to any server or log.
export const visitLink = (token, publicUrl) =>
  `${publicUrl ?? window.location.origin}/track#${token}`;

/** Other devices cannot open these, and WhatsApp does not even make them tappable. */
export const isLocalOnly = (link) =>
  ['localhost', '127.0.0.1', '[::1]'].includes(new URL(link).hostname);

export const requestMessage = ({ patient_name: name, scheduled_at: at }, hospital, link) =>
  `Hello ${name.split(' ')[0]}, this is ${hospital.name}. To help us plan the order `
  + `of patients around your ${formatTime(at)} appointment, please open the link below and press Allow to share your live location. `
  + `It is your choice, and you can stop at any time.\n\n${link}`;

export const lateMessage = ({ patient_name: name, scheduled_at: at }, hospital) =>
  `Hello ${name.split(' ')[0]}, this is ${hospital.name} about your ${formatTime(at)} appointment. `
  + 'Are you on your way? Please reply with the time you expect to arrive, or tell us if you cannot come.';

/** Opens the patient's chat with the message typed in; the user presses send there.
 *  Computers go straight to WhatsApp Web, phones to the app. */
export function whatsAppLink(phone, message = '') {
  const number = phone.replace('+', '');
  const text = encodeURIComponent(message);
  return /Android|iPhone|iPad/i.test(navigator.userAgent)
    ? `https://wa.me/${number}?text=${text}`
    : `https://web.whatsapp.com/send?phone=${number}&text=${text}`;
}

export const smsLink = (phone, message) => `sms:${phone}?body=${encodeURIComponent(message)}`;

/** "28.6304, 77.2177", as copied from a map, or null. */
export function parsePoint(text) {
  const parts = text.split(',').map((part) => part.trim());
  if (parts.length !== 2 || parts.some((part) => !/^-?\d+(\.\d+)?$/.test(part))) return null;
  const [lat, lng] = parts.map(Number);
  return Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? { lat, lng } : null;
}
