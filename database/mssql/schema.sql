IF OBJECT_ID('daily_summary') IS NULL
CREATE TABLE daily_summary (
  machine_id INT NOT NULL, machine_name NVARCHAR(80) NOT NULL, factory NVARCHAR(80) NOT NULL,
  summary_date DATE NOT NULL, samples INT NOT NULL, avg_temperature FLOAT NOT NULL,
  avg_vibration FLOAT NOT NULL, avg_health FLOAT NOT NULL, anomalies INT NOT NULL,
  CONSTRAINT pk_daily_summary PRIMARY KEY (machine_id, summary_date)
)
GO
CREATE OR ALTER PROCEDURE upsert_daily_summary
  @id INT, @name NVARCHAR(80), @factory NVARCHAR(80), @day DATE, @samples INT,
  @temperature FLOAT, @vibration FLOAT, @health FLOAT, @anomalies INT
AS
  MERGE daily_summary AS t
  USING (SELECT @id AS machine_id, @day AS summary_date) AS s
    ON t.machine_id = s.machine_id AND t.summary_date = s.summary_date
  WHEN MATCHED THEN UPDATE SET samples = @samples, avg_temperature = @temperature,
    avg_vibration = @vibration, avg_health = @health, anomalies = @anomalies
  WHEN NOT MATCHED THEN INSERT VALUES
    (@id, @name, @factory, @day, @samples, @temperature, @vibration, @health, @anomalies);
GO
CREATE OR ALTER VIEW factory_trend AS
SELECT factory, summary_date, AVG(avg_health) AS health, SUM(anomalies) AS anomalies,
       RANK() OVER (PARTITION BY summary_date ORDER BY AVG(avg_health)) AS worst_rank
FROM daily_summary GROUP BY factory, summary_date
GO
