export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_connected: boolean;
  database_dialect: string;
  broker_connected: boolean;
  ai_device: string;
}
