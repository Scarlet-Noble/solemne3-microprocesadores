// Backends del clúster para el failover del dashboard. Rol: Frontend.
// El dashboard usa primero el backend que lo sirvió; si deja de responder,
// prueba los de esta lista en orden. Pongan las IP reales de la red del laboratorio.
window.MICRO = {
  backends: [
    // Nombres mDNS (.local): sobreviven al cambio de IP del hotspot.
    'http://kali.local:8000',
    'http://Vicentes-MacBook-Pro.local:8000',
  ],
};
