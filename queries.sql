-- Q1
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events WHERE parcel_id = 1 ORDER BY id;

-- Q2
SELECT id, customer_id, status, weight_g
FROM parcels WHERE status = 'delivered';

-- Q3
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events WHERE parcel_id = 1
ORDER BY event_time DESC, id DESC LIMIT 10;

-- Q4
SELECT w.id, w.name, COUNT(e.id), COUNT(DISTINCT e.parcel_id)
FROM warehouses w JOIN tracking_events e ON e.warehouse_id = w.id
GROUP BY w.id, w.name ORDER BY w.id;
