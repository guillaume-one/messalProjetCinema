from flask import Flask, jsonify, render_template, redirect, url_for, request
import pymysql, os
import pymysql.cursors
from config import Config # Importe la configuration
import json
from datetime import datetime

app = Flask(__name__)

UPLOAD_FOLDER = 'static/Ressources/Images'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def get_db_connection():
    """Crée la connexion à MariaDB avec les identifiants de config.py."""
    return pymysql.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        cursorclass=pymysql.cursors.DictCursor # Renvoie les lignes sous forme de dictionnaires
        )

# Route unique pour la page d'accueil
@app.route('/testBDD')
def home():
    connection = None
    try:
        # 1. Connexion à la base
        connection = get_db_connection()

        # 2. Exécution de la requête SQL
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM film;")
            resultat = cursor.fetchone() # ou fetchall() pour obtenir tous les résultats

        # 3. Affichage du résultat au format JSON
        return jsonify({
            "statut": "succès",
            "message": "Connexion BDD réussie !",
            "donnees": resultat
        }), 200

    except pymysql.MySQLError as error:
        # En cas d'erreur de connexion ou SQL
        return jsonify({
            "statut": "erreur",
            "message": f"Impossible de se connecter : {str(error)}"
        }), 500

    finally:
        # 4. Fermeture obligatoire de la connexion
        if connection and connection.open:
            connection.close()

@app.route('/')
def index():

    co = get_db_connection()
    cursor = co.cursor()

    cursor.execute("SET lc_time_names = 'fr_FR';")

    requete = "SELECT seances.ID, DATE_FORMAT(horaire, '%W %e %M %Y à %H:%i') as horaire, id_film, id_salle, film.titre, salle.num, film.resume, film.affiche, film.interdiction FROM seances JOIN film ON film.ID = seances.id_film JOIN salle ON seances.id_salle = salle.ID ORDER BY horaire LIMIT 3;"
    cursor.execute(requete)

    prochaines_seances = cursor.fetchall()

    requete_film = "SELECT * FROM film;"
    cursor.execute(requete_film)
    films = cursor.fetchall()

    cursor.close()
    co.close()

    return render_template('index.html',prochaines_seances=prochaines_seances, films=films)

@app.route('/seances')
def seances():
    co = get_db_connection()
    cursor = co.cursor()

    cursor.execute("SET lc_time_names = 'fr_FR';")

    requete_film = requete_seances = """
            SELECT 
                salle.nom,
                film.id as id_film,
                film.titre,
                seances.version,
                DATE_FORMAT(seances.horaire, %s) AS horaire,
                film.affiche
            FROM seances
            JOIN salle ON seances.id_salle = salle.id
            JOIN film ON seances.id_film = film.id
            ORDER BY seances.horaire ASC;
        """
    cursor.execute(requete_film, ("%W %e %M %Y à %H:%i",))
    info_seances_films = cursor.fetchall()

    requete_film = "SELECT * FROM film;"
    cursor.execute(requete_film)
    films = cursor.fetchall()

    print(info_seances_films)

    cursor.close()
    co.close()

    return render_template('seances.html', info_seances_films=info_seances_films, films=films)

@app.route('/seance/<num_salle>')
def seance(num_salle):
    co = get_db_connection()
    cursor = co.cursor()

    requete_seance = """SELECT film.titre, seances.horaire, seances.version, film.interdiction FROM film
                      JOIN seances ON film.id = seances.id_film JOIN salle ON seances.id_salle = salle.ID 
                      WHERE salle.num = %s and seances.horaire > NOW() ORDER BY seances.horaire ASC;"""

    cursor.execute(requete_seance, num_salle)
    seances = cursor.fetchall()

    requete_film = "SELECT * FROM film;"
    cursor.execute(requete_film)
    films = cursor.fetchall()

    print(seances)
    cursor.close()
    co.close()

    return render_template('seance.html', seances=seances, num_salle=num_salle, films=films)

@app.route('/getseances/<num_salle>')
def seance_json(num_salle):
    co = get_db_connection()
    cursor = co.cursor()
    requete_seance = """SELECT film.titre, DATE_FORMAT(seances.horaire, %s) as horaire, seances.version, film.interdiction 
                        FROM film JOIN seances ON film.id = seances.id_film JOIN salle ON seances.id_salle = salle.ID
                        WHERE salle.num = %s and seances.horaire > NOW() ORDER BY seances.horaire ASC;"""

    cursor.execute(requete_seance, ("%Hh%i", num_salle))
    seances = cursor.fetchall()
    for seance in seances:
        if seance['interdiction'] != 0:
            seance['interdiction'] = 1
        else:
            seance['interdiction'] = 0
    cursor.close()
    co.close()

    return jsonify(seances)

@app.route('/film/')
def film_sans_variable():
    return redirect(url_for('films'))

@app.route('/films')
def films():
    co = get_db_connection()
    cursor = co.cursor()

    requete = "SELECT * FROM film;"
    cursor.execute(requete)

    films = cursor.fetchall()

    cursor.close()
    co.close()

    return render_template('films.html', films=films)

@app.route('/film/<id_film>')
def film(id_film):
    co = get_db_connection()
    cursor = co.cursor()

    requete = "SELECT * FROM film WHERE ID = %s"
    cursor.execute(requete, id_film)

    film_info = cursor.fetchone()

    requete_film = "SELECT * FROM film;"
    cursor.execute(requete_film)
    films = cursor.fetchall()
    cursor.execute("SET lc_time_names = 'fr_FR';")
    requete_seances = """
    SELECT salle.num, seances.version, DATE_FORMAT(seances.horaire, %s) as horaire FROM seances JOIN salle ON seances.id_salle=salle.id JOIN film ON seances.id_film=film.id WHERE seances.id_film = %s;"""
    cursor.execute(requete_seances, ("%W %e %M %Y à %H:%i", id_film))

    seances = cursor.fetchall()

    co.close()
    cursor.close()

    if film_info:
        return render_template('film.html', film_info=film_info, films=films, seances=seances)
    else:
        return redirect(url_for('films'))

@app.route('/admin')
def accueil_admin():
    return render_template('admin/index.html')

@app.route('/admin/add_film')
def formulaire():
    succes = False
    return render_template('admin/add_film.html', succes=succes)

@app.route('/add_film', methods=['POST'])
def add_film():
    LANGUE = ['francais', 'anglais']

    titre = request.form.get('titre', "").strip()
    langue = request.form.get('langue', "francais")
    duree = int(request.form.get('duree'))
    interdiction = bool(request.form.get('interdiction'))
    resume = request.form.get('resume', "").strip()
    
    image = request.files.get('affiche', "")
    nom_image = None

    erreur_saisie = False

    if langue not in LANGUE:
        print("Erreur langue")
        erreur_saisie = True

    if not duree or duree < int(1) or duree > int(600):
        erreur_saisie = True

    if len(resume) > 600:
        erreur_saisie = True

    if titre == "" or resume == "":
        erreur_saisie = True

    if erreur_saisie:
            message_succes = "Le formulaire contient des erreurs, merci de vérifier vos informations."
            succes = True
    else:
        message_succes = "Le film " + titre + " est enregistré."
        if image and image.filename != '':
            nom_image = image.filename

            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

            image.save(os.path.join(app.config['UPLOAD_FOLDER'], nom_image))

        co = get_db_connection()
        cursor = co.cursor()

        sql = "INSERT INTO film (titre, resume, duree, interdiction, langue, affiche) VALUES (%s, %s, %s, %s, %s, %s);"

        cursor.execute(sql, (titre, resume, duree, interdiction, langue, nom_image))
        co.commit()

        succes = True

    return render_template('admin/add_film.html', succes=succes, film=titre, message_succes=message_succes)

@app.route('/admin/add_seance')
def formulaire_seance():
    co = get_db_connection()
    cursor = co.cursor()

    requete_film = "SELECT * FROM film;"
    cursor.execute(requete_film)
    films = cursor.fetchall()

    requete_salle = "SELECT * FROM salle;"
    cursor.execute(requete_salle)
    salles = cursor.fetchall()

    succes = False

    return render_template('admin/add_seance.html', succes=succes, films=films, salles=salles)

@app.route('/add_seance', methods=['POST'])
def add_seance():
    co = get_db_connection()
    cursor = co.cursor()

    id_film = int(request.form.get('film'))
    id_salle = int(request.form.get('salle'))
    horaire = request.form.get('horaire')
    version = request.form.get('langue')

    requete_sql = "INSERT INTO seances (horaire, id_salle, id_film, version) VALUES (%s, %s, %s, %s)"
    cursor.execute(requete_sql, (horaire, id_salle, id_film, version))
    co.commit()

    requete_film = "SELECT * FROM film WHERE id = %s"
    cursor.execute(requete_film, id_film)
    titre = cursor.fetchone()["titre"]

    heure_affichage = datetime.fromisoformat(horaire).strftime("%d/%m/%Y à %Hh%M")

    message_succes = "La séance du " + heure_affichage + " concernant le film " + titre + " a bien été enregistrée."
    
    succes = True

    return render_template('admin/add_seance.html', succes=succes, film=titre, message_succes=message_succes)

from update_date import mettre_a_jour_seances

mettre_a_jour_seances()

if __name__ == '__main__':
    app.run(debug=True)