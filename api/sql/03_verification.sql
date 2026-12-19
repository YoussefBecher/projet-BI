USE dw_ventes;
SELECT 'fact_ventes' t, COUNT(*) n FROM fact_ventes UNION ALL   -- 1000
SELECT 'dim_clients', COUNT(*) FROM dim_clients UNION ALL        -- 500
SELECT 'dim_produits', COUNT(*) FROM dim_produits UNION ALL      -- 200
SELECT 'dim_magasins', COUNT(*) FROM dim_magasins UNION ALL      -- 10
SELECT 'dim_temps', COUNT(*) FROM dim_temps;                     -- 2192
SELECT ROUND(SUM(Montant_Vente),0) AS CA_total FROM fact_ventes; -- 7770823
SELECT t.Annee, ROUND(SUM(f.Montant_Vente),0) AS CA
FROM fact_ventes f JOIN dim_temps t ON t.Date = f.Date_Vente
GROUP BY t.Annee ORDER BY t.Annee;
SELECT m.Nom_Magasin, ROUND(SUM(f.Montant_Vente),0) AS CA
FROM fact_ventes f JOIN dim_magasins m ON m.ID_Magasin = f.ID_Magasin
GROUP BY m.Nom_Magasin ORDER BY CA DESC;
SELECT p.Categorie, ROUND(SUM(f.Montant_Vente),0) AS CA
FROM fact_ventes f JOIN dim_produits p ON p.Produit_ID = f.Produit_ID
GROUP BY p.Categorie ORDER BY CA DESC;
