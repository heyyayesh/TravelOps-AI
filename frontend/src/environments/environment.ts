// Day 1: dashboard reads straight from ingestion-service (no Mongo/ops-backend
// running yet). Day 2+: switch opsBackendUrl on and read incidents from there
// instead, once ops-backend + Mongo are up — see IncidentService.useOpsBackend.
export const environment = {
  production: false,
  ingestionServiceUrl: 'http://localhost:4001/api',
  opsBackendUrl: 'http://localhost:8080/api',
  aiCoreUrl: 'http://localhost:4002',
  useOpsBackend: false
};
