-- Entrepot de donnees : dw_ventes (MySQL 8)
DROP DATABASE IF EXISTS dw_ventes;
CREATE DATABASE dw_ventes CHARACTER SET utf8mb4;
USE dw_ventes;

CREATE TABLE dim_clients (
  ID_Client VARCHAR(10) PRIMARY KEY, Nom_Client VARCHAR(100), Email VARCHAR(150),
  Genre VARCHAR(10), Ville VARCHAR(50), Pays VARCHAR(50),
  Date_Naissance DATE, Age INT, Date_Inscription DATE);
CREATE TABLE dim_produits (
  Produit_ID VARCHAR(10) PRIMARY KEY, Nom_Produit VARCHAR(150), Categorie VARCHAR(50),
  Sous_Categorie VARCHAR(50), Marque VARCHAR(100), Prix DECIMAL(10,2), Devise VARCHAR(5),
  Prix_Original DECIMAL(10,2), Devise_Origine VARCHAR(5), Date_Lancement DATE);
CREATE TABLE dim_magasins (
  ID_Magasin VARCHAR(5) PRIMARY KEY, Nom_Magasin VARCHAR(100), Ville VARCHAR(50),
  Responsable VARCHAR(100), Date_Ouverture DATE);
CREATE TABLE dim_temps (
  ID_Temps INT PRIMARY KEY, Date DATE, Annee INT, Trimestre VARCHAR(2),
  Mois INT, Nom_Mois VARCHAR(15), Jour INT);
CREATE TABLE fact_ventes (
  Id_Vente VARCHAR(10) PRIMARY KEY, Date_Vente DATE, ID_Magasin VARCHAR(5),
  Client_Id VARCHAR(10), Produit_ID VARCHAR(10), Prix_Unitaire_TND DECIMAL(10,2),
  Quantite INT, Remise DECIMAL(3,2), Montant_Vente DECIMAL(12,2),
  FOREIGN KEY (ID_Magasin) REFERENCES dim_magasins(ID_Magasin),
  FOREIGN KEY (Client_Id) REFERENCES dim_clients(ID_Client),
  FOREIGN KEY (Produit_ID) REFERENCES dim_produits(Produit_ID));
