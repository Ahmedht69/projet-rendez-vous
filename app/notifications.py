"""Envoi des e-mails de confirmation aux clients."""
import smtplib
from email.message import EmailMessage

from flask import current_app

from . import metrics


def envoyer_email(destinataire, sujet, corps):
    cfg = current_app.config
    if not cfg["SMTP_HOTE"]:
        return False
    message = EmailMessage()
    message["From"] = cfg["EMAIL_EXPEDITEUR"]
    message["To"] = destinataire
    message["Subject"] = sujet
    message.set_content(corps)
    try:
        with smtplib.SMTP(cfg["SMTP_HOTE"], cfg["SMTP_PORT"], timeout=5) as smtp:
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as erreur:
        metrics.EMAILS.labels(resultat="echec").inc()
        current_app.logger.error("Envoi d'e-mail impossible : %s", erreur)
        return False
    metrics.EMAILS.labels(resultat="succes").inc()
    return True


def notifier_rdv(rdv, evenement):
    date_txt = rdv.debut.strftime("%d/%m/%Y à %H:%M")
    sujets = {
        "cree": "Votre demande de rendez-vous a bien été enregistrée",
        "confirme": "Votre rendez-vous est confirmé",
        "annule": "Votre rendez-vous a été annulé",
    }
    corps = (
        f"Bonjour {rdv.client.prenom},\n\n"
        f"Rendez-vous : {rdv.prestation.nom}\n"
        f"Praticien : {rdv.praticien.nom} ({rdv.praticien.specialite})\n"
        f"Date : {date_txt}\n"
        f"Statut : {rdv.libelle_statut}\n\n"
        "L'équipe PlaniRDV"
    )
    return envoyer_email(rdv.client.email, sujets[evenement], corps)
