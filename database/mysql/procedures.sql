DELIMITER //
CREATE PROCEDURE machine_report(IN p_machine INT)
BEGIN
  SELECT SUBSTR(ts, 1, 10) AS day, COUNT(*) AS samples, ROUND(AVG(health), 1) AS health,
         SUM(anomaly) AS anomalies
  FROM readings WHERE machine_id = p_machine GROUP BY SUBSTR(ts, 1, 10) ORDER BY day;
END //
DELIMITER ;
