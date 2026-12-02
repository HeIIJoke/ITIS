export const permissions = Object.freeze({
  guest: ['public'],
  student: ['public', 'account', 'schedule'],
  teacher: ['public', 'account', 'schedule'],
  admin: ['public', 'account', 'schedule', 'admin'],
});
export function canAccess(account, access = 'public') {
  if (access === 'guest') return !account;
  if (access === 'account') return Boolean(account);
  return (permissions[account?.role] ?? permissions.guest).includes(access);
}
