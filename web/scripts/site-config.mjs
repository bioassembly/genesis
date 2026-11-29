export const origin = process.env.GENESIS_SITE || undefined;
const configuredBase = (process.env.GENESIS_BASE_PATH || '/').replace(/\/$/, '');
if (configuredBase && !/^(?:\/[\w-][\w.-]*)+$/.test(configuredBase)) {
  throw new Error('GENESIS_BASE_PATH must be an absolute site path such as /genesis');
}
if (origin && !/^https?:\/\/[^/?#]+\/?$/.test(origin)) {
  throw new Error('GENESIS_SITE must be a site origin');
}
export const base = configuredBase || '/';
