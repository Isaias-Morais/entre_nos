export const HOME_TIMEZONE_OPTIONS: ReadonlyArray<{
  value: string;
  label: string;
}> = [
  { value: 'America/Sao_Paulo', label: 'São Paulo / Brasília (America/Sao_Paulo)' },
  { value: 'America/Manaus', label: 'Manaus (America/Manaus)' },
  { value: 'America/Fortaleza', label: 'Fortaleza (America/Fortaleza)' },
  { value: 'America/Recife', label: 'Recife (America/Recife)' },
  { value: 'America/Belem', label: 'Belém (America/Belem)' },
  { value: 'America/Cuiaba', label: 'Cuiabá (America/Cuiaba)' },
  { value: 'America/Porto_Velho', label: 'Porto Velho (America/Porto_Velho)' },
  { value: 'America/Rio_Branco', label: 'Rio Branco (America/Rio_Branco)' },
  { value: 'America/Noronha', label: 'Fernando de Noronha (America/Noronha)' },
  { value: 'Europe/Lisbon', label: 'Lisboa (Europe/Lisbon)' },
  { value: 'Europe/Madrid', label: 'Madri (Europe/Madrid)' },
  { value: 'Europe/London', label: 'Londres (Europe/London)' },
  { value: 'Europe/Paris', label: 'Paris (Europe/Paris)' },
  { value: 'Europe/Berlin', label: 'Berlim (Europe/Berlin)' },
  { value: 'America/New_York', label: 'Nova York (America/New_York)' },
  { value: 'America/Chicago', label: 'Chicago (America/Chicago)' },
  { value: 'America/Los_Angeles', label: 'Los Angeles (America/Los_Angeles)' },
  { value: 'America/Toronto', label: 'Toronto (America/Toronto)' },
  { value: 'America/Buenos_Aires', label: 'Buenos Aires (America/Buenos_Aires)' },
  { value: 'America/Santiago', label: 'Santiago (America/Santiago)' },
  { value: 'UTC', label: 'UTC' },
];

export function formatToDateTimeLocalValue(
  isoUtc: string | null | undefined,
  timeZone: string,
): string {
  if (!isoUtc) return '';
  const ms = Date.parse(isoUtc);
  if (!Number.isFinite(ms)) return '';

  try {
    const parts = new Intl.DateTimeFormat('sv-SE', {
      timeZone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(new Date(ms));

    const getPart = (type: string) =>
      parts.find((part) => part.type === type)?.value ?? '';
    const hourRaw = getPart('hour');
    const hour = hourRaw === '24' ? '00' : hourRaw;
    return `${getPart('year')}-${getPart('month')}-${getPart('day')}T${hour}:${getPart('minute')}`;
  } catch {
    return '';
  }
}

export function extractShortCityFromTimeZone(timeZone: string): string {
  const parts = timeZone.split('/');
  const city = parts[parts.length - 1] ?? timeZone;
  return city.replaceAll('_', ' ');
}
