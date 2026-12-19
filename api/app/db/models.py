"""Modèles ORM du modèle en étoile (entrepôt dw_ventes)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Client(Base):
    __tablename__ = "dim_clients"

    id_client: Mapped[str] = mapped_column("ID_Client", String(10), primary_key=True)
    nom_client: Mapped[str] = mapped_column("Nom_Client", String(100))
    email: Mapped[str | None] = mapped_column("Email", String(150))
    genre: Mapped[str | None] = mapped_column("Genre", String(10))
    ville: Mapped[str | None] = mapped_column("Ville", String(50))
    pays: Mapped[str | None] = mapped_column("Pays", String(50))
    date_naissance: Mapped[date | None] = mapped_column("Date_Naissance", Date)
    age: Mapped[int | None] = mapped_column("Age", Integer)
    date_inscription: Mapped[date | None] = mapped_column("Date_Inscription", Date)


class Produit(Base):
    __tablename__ = "dim_produits"

    produit_id: Mapped[str] = mapped_column("Produit_ID", String(10), primary_key=True)
    nom_produit: Mapped[str] = mapped_column("Nom_Produit", String(150))
    categorie: Mapped[str | None] = mapped_column("Categorie", String(50))
    sous_categorie: Mapped[str | None] = mapped_column("Sous_Categorie", String(50))
    marque: Mapped[str | None] = mapped_column("Marque", String(100))
    prix: Mapped[Decimal | None] = mapped_column("Prix", Numeric(10, 2))
    devise: Mapped[str | None] = mapped_column("Devise", String(5))
    prix_original: Mapped[Decimal | None] = mapped_column("Prix_Original", Numeric(10, 2))
    devise_origine: Mapped[str | None] = mapped_column("Devise_Origine", String(5))
    date_lancement: Mapped[date | None] = mapped_column("Date_Lancement", Date)


class Magasin(Base):
    __tablename__ = "dim_magasins"

    id_magasin: Mapped[str] = mapped_column("ID_Magasin", String(5), primary_key=True)
    nom_magasin: Mapped[str] = mapped_column("Nom_Magasin", String(100))
    ville: Mapped[str | None] = mapped_column("Ville", String(50))
    responsable: Mapped[str | None] = mapped_column("Responsable", String(100))
    date_ouverture: Mapped[date | None] = mapped_column("Date_Ouverture", Date)


class Temps(Base):
    __tablename__ = "dim_temps"

    id_temps: Mapped[int] = mapped_column("ID_Temps", Integer, primary_key=True)
    date: Mapped[date] = mapped_column("Date", Date)
    annee: Mapped[int] = mapped_column("Annee", Integer)
    trimestre: Mapped[str] = mapped_column("Trimestre", String(2))
    mois: Mapped[int] = mapped_column("Mois", Integer)
    nom_mois: Mapped[str] = mapped_column("Nom_Mois", String(15))
    jour: Mapped[int] = mapped_column("Jour", Integer)


class Vente(Base):
    __tablename__ = "fact_ventes"

    id_vente: Mapped[str] = mapped_column("Id_Vente", String(10), primary_key=True)
    date_vente: Mapped[date] = mapped_column("Date_Vente", Date)
    id_magasin: Mapped[str] = mapped_column(
        "ID_Magasin", String(5), ForeignKey("dim_magasins.ID_Magasin")
    )
    client_id: Mapped[str] = mapped_column(
        "Client_Id", String(10), ForeignKey("dim_clients.ID_Client")
    )
    produit_id: Mapped[str] = mapped_column(
        "Produit_ID", String(10), ForeignKey("dim_produits.Produit_ID")
    )
    prix_unitaire_tnd: Mapped[Decimal] = mapped_column("Prix_Unitaire_TND", Numeric(10, 2))
    quantite: Mapped[int] = mapped_column("Quantite", Integer)
    remise: Mapped[Decimal] = mapped_column("Remise", Numeric(3, 2))
    montant_vente: Mapped[Decimal] = mapped_column("Montant_Vente", Numeric(12, 2))
