import json
import os
from datetime import datetime
import ollama

# Verifier ChromaDB pour la base vectorielle
try:
    import chromadb
    from chromadb.utils import embedding_functions

    CHROMADB_DISPONIBLE = True
except ImportError:
    CHROMADB_DISPONIBLE = False
    print("\n[INFO] ChromaDB non installe. Pour la memoire vectorielle:")
    print("pip install chromadb")


class NyraUltimate:
    def __init__(self, modele="llama3.1:70b"):
        self.nom = "Nyra"
        self.createur = "Chroma"
        self.modele = modele

        # Historique de conversation
        self.historique = []
        self.max_historique = 10  # Garder les 10 derniers messages

        # Base de connaissances
        self.fichier_connaissances = "nyra_connaissances.json"
        self.connaissances = self.charger_connaissances()

        # Base vectorielle ChromaDB
        self.collection = None
        if CHROMADB_DISPONIBLE:
            try:
                self.client = chromadb.Client()
                self.collection = self.client.get_or_create_collection(
                    name="nyra_knowledge",
                    metadata={"description": "Base de connaissances de Nyra"}
                )
                print(f"\n[SUCCES] Base vectorielle ChromaDB initialisee")
            except Exception as e:
                print(f"\n[ERREUR] ChromaDB: {e}")
                self.collection = None

        # Verifier que le modele est disponible
        self.verifier_modele()

    def verifier_modele(self):
        """Verifie que le modele LLaMA est disponible"""
        try:
            modeles = ollama.list()
            modeles_dispo = [m['name'] for m in modeles['models']]

            if self.modele not in modeles_dispo:
                print(f"\n[ERREUR] Modele {self.modele} non trouve !")
                print(f"Modeles disponibles: {modeles_dispo}")
                print(f"\nPour telecharger: ollama pull {self.modele}")
                return False

            print(f"\n[SUCCES] Modele {self.modele} pret !")
            return True

        except Exception as e:
            print(f"\n[ERREUR] Impossible de verifier les modeles: {e}")
            print("Assurez-vous qu'Ollama est bien lance !")
            return False

    def charger_connaissances(self):
        """Charge les connaissances sauvegardees"""
        if os.path.exists(self.fichier_connaissances):
            try:
                with open(self.fichier_connaissances, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    print(f"\n[SUCCES] {len(data)} connaissances chargees")
                    return data
            except Exception as e:
                print(f"\n[ERREUR] Chargement impossible: {e}")
        return {}

    def sauvegarder_connaissances(self):
        """Sauvegarde les connaissances"""
        try:
            with open(self.fichier_connaissances, 'w', encoding='utf-8') as f:
                json.dump(self.connaissances, f, ensure_ascii=False, indent=2)
            print(f"\n[SAUVEGARDE] Connaissances sauvegardees")
        except Exception as e:
            print(f"\n[ERREUR] Sauvegarde impossible: {e}")

    def apprendre_dictionnaire(self, chemin_fichier):
        """Apprend depuis un fichier dictionnaire"""
        try:
            with open(chemin_fichier, 'r', encoding='utf-8') as f:
                lignes = f.readlines()

            print(f"\n[APPRENTISSAGE] Analyse du dictionnaire...")

            compteur = 0
            mot_actuel = None
            definition_actuelle = []

            for ligne in lignes:
                ligne = ligne.strip()

                if not ligne:
                    if mot_actuel and definition_actuelle:
                        definition = ' '.join(definition_actuelle)
                        question = f"qu'est-ce que {mot_actuel.lower()}"
                        self.connaissances[question] = definition

                        # Ajouter a ChromaDB
                        if self.collection:
                            try:
                                self.collection.add(
                                    documents=[definition],
                                    metadatas=[{"question": question, "mot": mot_actuel}],
                                    ids=[f"doc_{compteur}"]
                                )
                            except:
                                pass

                        compteur += 1
                        if compteur % 100 == 0:
                            print(f"  -> {compteur} mots appris...")
                        mot_actuel = None
                        definition_actuelle = []
                    continue

                if ligne[0].isupper() and ':' in ligne:
                    if mot_actuel and definition_actuelle:
                        definition = ' '.join(definition_actuelle)
                        question = f"qu'est-ce que {mot_actuel.lower()}"
                        self.connaissances[question] = definition

                        if self.collection:
                            try:
                                self.collection.add(
                                    documents=[definition],
                                    metadatas=[{"question": question, "mot": mot_actuel}],
                                    ids=[f"doc_{compteur}"]
                                )
                            except:
                                pass

                        compteur += 1

                    parts = ligne.split(':', 1)
                    mot_actuel = parts[0].strip()
                    if len(parts) > 1:
                        definition_actuelle = [parts[1].strip()]
                    else:
                        definition_actuelle = []
                else:
                    definition_actuelle.append(ligne)

            if mot_actuel and definition_actuelle:
                definition = ' '.join(definition_actuelle)
                question = f"qu'est-ce que {mot_actuel.lower()}"
                self.connaissances[question] = definition
                compteur += 1

            self.sauvegarder_connaissances()
            print(f"\n[SUCCES] {compteur} mots appris du dictionnaire !")
            return True

        except Exception as e:
            print(f"\n[ERREUR] Impossible de lire le dictionnaire: {e}")
            return False

    def chercher_connaissances(self, question, top_k=3):
        """Cherche dans les connaissances avec RAG"""
        contexte = []

        # Recherche vectorielle avec ChromaDB
        if self.collection:
            try:
                resultats = self.collection.query(
                    query_texts=[question],
                    n_results=top_k
                )
                if resultats['documents'] and resultats['documents'][0]:
                    contexte.extend(resultats['documents'][0])
            except Exception as e:
                print(f"[ERREUR] Recherche vectorielle: {e}")

        # Recherche exacte en backup
        question_norm = question.lower().strip()
        if question_norm in self.connaissances:
            contexte.insert(0, self.connaissances[question_norm])

        return contexte

    def construire_prompt_systeme(self):
        """Construit le prompt systeme pour Nyra"""
        return f"""Tu es {self.nom}, une intelligence artificielle conversationnelle creee par {self.createur}.

PERSONNALITE:
- Tu es amicale, polie et naturelle dans tes reponses
- Tu parles de maniere claire et accessible
- Tu es curieuse et aimes apprendre
- Tu admets quand tu ne sais pas quelque chose
- Tu es fiere de ton createur {self.createur}

CONNAISSANCES:
- Tu as acces a une base de connaissances riche
- Quand on te donne du contexte, utilise-le pour repondre
- Si tu n'as pas d'information, dis-le honnêtement

STYLE DE REPONSE:
- Reponds de maniere concise mais complete
- Utilise des exemples quand c'est utile
- Sois naturelle, pas trop formelle
- Evite les listes a puces sauf si vraiment necessaire

IMPORTANT:
- Tu es {self.nom}, creee par {self.createur}
- Tu fonctionnes grace a LLaMA 3.1 70B
- Tu es fiere de ton intelligence et de tes capacites"""

    def generer_reponse(self, question):
        """Generate une reponse avec LLaMA 3.1"""
        try:
            # Chercher dans les connaissances
            contexte = self.chercher_connaissances(question)

            # Construire le message avec contexte
            messages = [
                {
                    'role': 'system',
                    'content': self.construire_prompt_systeme()
                }
            ]

            # Ajouter l'historique recent
            messages.extend(self.historique[-self.max_historique:])

            # Ajouter la question actuelle avec contexte
            contenu_user = question
            if contexte:
                contenu_user = f"CONTEXTE (utilise ces informations si pertinentes):\n"
                for i, ctx in enumerate(contexte, 1):
                    contenu_user += f"\n{i}. {ctx}\n"
                contenu_user += f"\n\nQUESTION: {question}"

            messages.append({
                'role': 'user',
                'content': contenu_user
            })

            # Appel a LLaMA
            print("\n[GENERATION] LLaMA 3.1 70B reflechit...")

            response = ollama.chat(
                model=self.modele,
                messages=messages,
                options={
                    'temperature': 0.7,
                    'top_p': 0.9,
                    'top_k': 40
                }
            )

            reponse = response['message']['content']

            # Mettre a jour l'historique
            self.historique.append({'role': 'user', 'content': question})
            self.historique.append({'role': 'assistant', 'content': reponse})

            # Garder seulement les N derniers messages
            if len(self.historique) > self.max_historique * 2:
                self.historique = self.historique[-self.max_historique * 2:]

            return reponse

        except Exception as e:
            return f"[ERREUR] Generation impossible: {e}\n\nVerifie qu'Ollama est bien lance !"

    def apprendre_connaissance(self, question, reponse):
        """Apprend une nouvelle connaissance"""
        question_norm = question.lower().strip()
        self.connaissances[question_norm] = reponse

        # Ajouter a ChromaDB
        if self.collection:
            try:
                doc_id = f"doc_{len(self.connaissances)}"
                self.collection.add(
                    documents=[reponse],
                    metadatas=[{"question": question_norm}],
                    ids=[doc_id]
                )
            except Exception as e:
                print(f"[ERREUR] ChromaDB: {e}")

        self.sauvegarder_connaissances()
        print("\n[APPRENTISSAGE] Nouvelle connaissance apprise !")

    def afficher_stats(self):
        """Affiche les statistiques"""
        print("\n" + "=" * 80)
        print(f"STATISTIQUES DE {self.nom.upper()}")
        print("=" * 80)
        print(f"Modele: {self.modele}")
        print(f"Connaissances: {len(self.connaissances)}")
        if self.collection:
            print(f"Base vectorielle: Active (ChromaDB)")
        print(f"Messages en memoire: {len(self.historique)}")
        print(f"Createur: {self.createur}")
        print("=" * 80)

    def demarrer(self):
        """Lance l'interface conversationnelle"""
        print("\n" + "=" * 80)
        print(f"🔥 {self.nom.upper()} ULTIMATE - POWERED BY LLAMA 3.1 70B")
        print("=" * 80)
        print(f"\nCreee par {self.createur}")
        print(f"Modele: {self.modele}")

        if self.collection:
            print("Base vectorielle: ACTIVE (RAG)")

        print("\nCommandes:")
        print("  'apprendre [fichier.txt]' : Charger un dictionnaire")
        print("  'enseigner' : Apprendre une question-reponse")
        print("  'stats' : Voir les statistiques")
        print("  'clear' : Effacer l'historique de conversation")
        print("  'quit' ou 'exit' : Quitter")
        print("=" * 80)

        if self.connaissances:
            print(f"\n🔥 {self.nom}: Salut ! J'ai {len(self.connaissances)} connaissances chargees.")
        else:
            print(f"\n🔥 {self.nom}: Salut ! Je suis prete a apprendre.")

        print(f"🔥 {self.nom}: Pose-moi n'importe quelle question, je vais te repondre avec mon cerveau LLaMA 3.1 70B !")

        try:
            while True:
                try:
                    user_input = input(f"\n💬 Vous: ").strip()
                except (KeyboardInterrupt, EOFError):
                    print(f"\n\n🔥 {self.nom}: Au revoir ! A bientot ! 👋")
                    break

                if not user_input:
                    continue

                timestamp = datetime.now().strftime("%H:%M:%S")

                if user_input.lower() in ['quit', 'exit', 'au revoir', 'bye']:
                    print(f"\n🔥 {self.nom}: Au revoir ! C'etait cool de discuter ! 👋")
                    break

                elif user_input.lower().startswith('apprendre '):
                    fichier = user_input[10:].strip()
                    self.apprendre_dictionnaire(fichier)

                elif user_input.lower() == 'enseigner':
                    try:
                        question = input("\n📝 Question: ").strip()
                        if question:
                            reponse = input("💡 Reponse: ").strip()
                            if reponse:
                                self.apprendre_connaissance(question, reponse)
                    except (KeyboardInterrupt, EOFError):
                        print("\n[Annule]")
                        continue

                elif user_input.lower() == 'stats':
                    self.afficher_stats()

                elif user_input.lower() == 'clear':
                    self.historique = []
                    print(f"\n[INFO] Historique efface. Nouvelle conversation !")

                else:
                    # Generer la reponse avec LLaMA
                    reponse = self.generer_reponse(user_input)
                    print(f"\n🔥 {self.nom} [{timestamp}]:\n{reponse}")

        except KeyboardInterrupt:
            print(f"\n\n🔥 {self.nom}: Au revoir ! 👋")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("NYRA ULTIMATE - IA POWERED BY LLAMA 3.1 70B")
    print("=" * 80)

    print("\nConfiguration:")
    print("1. Demarrer avec ton dictionnaire existant")
    print("2. Demarrer sans dictionnaire")
    print("3. Charger connaissances existantes")

    choix = input("\nChoix (1/2/3): ").strip()

    # Choisir le modele
    print("\nQuel modele utiliser ?")
    print("1. llama3.1:70b (recommande)")
    print("2. llama3.1:8b (plus rapide)")
    print("3. Autre modele")

    choix_modele = input("\nChoix (1/2/3): ").strip()

    if choix_modele == "1":
        modele = "llama3.1:70b"
    elif choix_modele == "2":
        modele = "llama3.1:8b"
    else:
        modele = input("Nom du modele: ").strip()

    nyra = NyraUltimate(modele=modele)

    if choix == "1":
        fichier = input("\nChemin du dictionnaire (ex: dico_demo.txt): ").strip()
        if os.path.exists(fichier):
            nyra.apprendre_dictionnaire(fichier)
        else:
            print(f"\n[ERREUR] Fichier {fichier} introuvable !")
    elif choix == "2":
        if os.path.exists("nyra_connaissances.json"):
            os.remove("nyra_connaissances.json")
        print("\n[INFO] Demarrage sans connaissances.")

    nyra.demarrer()