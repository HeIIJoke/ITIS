export const permissions = Object.freeze({
  guest: ['public'],
  student: ['public', 'account', 'schedule', 'disciplines'],
  teacher: ['public', 'account', 'schedule', 'disciplines'],
  admin: ['public', 'account', 'schedule', 'disciplines', 'admin'],
});
export function canAccess(account, access = 'public') {
  if (access === 'guest') return !account;
  if (access === 'account') return Boolean(account);
  return (permissions[account?.role] ?? permissions.guest).includes(access);
}
