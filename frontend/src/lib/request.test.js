import { expect, it } from 'vitest';
import { isLocalOnly, parsePoint, requestMessage, visitLink, whatsAppLink } from './request.js';

it('builds a message with a private link', () => {
  expect(isLocalOnly(visitLink('abc'))).toBe(true);
  const link = visitLink('abc', 'https://a-b.trycloudflare.com');
  expect(link).toBe('https://a-b.trycloudflare.com/track#abc');
  expect(isLocalOnly(link)).toBe(false);
  const message = requestMessage(
    { patient_name: 'Tara Sen', scheduled_at: '2030-01-01T10:00:00Z' }, { name: 'City & Co' }, link,
  );
  const url = new URL(whatsAppLink('+919876543210', message));
  expect(url.origin + url.pathname).toBe('https://web.whatsapp.com/send');
  expect(url.searchParams.get('phone')).toBe('919876543210');
  expect(url.searchParams.get('text')).toBe(message);
  expect(message).toContain('Hello Tara, this is City & Co');
  expect(message.split('\n').at(-1)).toBe(link); // alone on its line, so it is tappable
});

it('reads coordinates copied from a map', () => {
  expect(parsePoint(' 28.6304, 77.2177 ')).toEqual({ lat: 28.6304, lng: 77.2177 });
  for (const bad of ['', '28.6', 'Delhi', '91, 77', '28.6, 77.2, 1', '28.6,']) {
    expect(parsePoint(bad)).toBeNull();
  }
});
