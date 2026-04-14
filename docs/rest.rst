Contratto REST (riepilogo)
==========================

.. list-table::
   :header-rows: 1
   :widths: 10 30 60

   * - Metodo
     - Percorso
     - Note
   * - ``GET``
     - ``/``
     - Probe di servizio (stringa statica).
   * - ``POST``
     - ``/api/v1/target_list``
     - Body: :class:`app.models.ObjectTargetListPayload`.
   * - ``POST``
     - ``/api/v1/neocp_confirmation``
     - Body: :class:`app.models.NeocpConfirmationPayload`.
   * - ``POST``
     - ``/api/v1/twilight``
     - Body: :class:`app.models.ObserverCoordinates`.
   * - ``POST``
     - ``/api/v1/sun_moon``
     - Body: :class:`app.models.ObserverCoordinates`.
   * - ``POST``
     - ``/api/v1/object_ephemeris``
     - Body: :class:`app.models.ObjectEphemerisPayload`.

In caso di successo la risposta ha forma ``{"data": ...}``.
