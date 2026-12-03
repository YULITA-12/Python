SELECT age, purpose, credit_amount, duration, risk FROM credits WHERE risk = 'bad' AND credit_amount > 5000 ORDER BY credit_amount DESC LIMIT 10;

SELECT purpose, COUNT(*) AS n, ROUND(AVG(credit_amount), 2) AS avg_amount FROM credits GROUP BY purpose ORDER BY n DESC;

SELECT risk, COUNT(*) AS n, ROUND(AVG(duration), 2) AS avg_duration, ROUND(AVG(credit_amount), 2) AS avg_amount FROM credits GROUP BY risk;

SELECT purpose, COUNT(*) AS n, ROUND(100.0 * AVG(CASE WHEN risk='bad' THEN 1 ELSE 0 END), 2) AS bad_pct FROM credits GROUP BY purpose HAVING COUNT(*) >= 30 ORDER BY bad_pct DESC;
