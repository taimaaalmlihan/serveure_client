#!/usr/bin/env python3

import os, select, socket, sys, time,signal

MAXBYTES = 4096
HOST = '127.0.0.1'  # localhost
PORT = 2005         # Port to listen 

mots_client = """
Bienvenue 
Commandes disponibles:
     * @Admin BLABLA envoie BLABLA à l'administrateur
     * @tous BLABLA envoie BLABLA à tous les clients
     * @toto BLABLA envoie BLABLA à tous les clients dont le pseudo est toto
     * @toto @soso @dodo BLABLA envoie BLABLA à tous les clients dont le pseudo toto soso dodo
     * !list demande la liste des pseudos avec leurs étas
     * Crtl+D, Ctrl+C : se déconnecte
Clients actuellement connecté.
"""
mots_serveur = """
Commandes disponibles
    * @tous BLABLA"envoie BLABLA à tous les clients
    * @tous BLABLA envoie BLABLA à tous les clients
    * @toto BLABLA envoie BLABLA à tous les clients dont le pseudo est toto
    * @toto @soso @dodo BLABLA envoie BLABLA à tous les clients dont le pseudo toto soso dodo
    * !list demande la liste des pseudos avec leurs étas
    * @toto !ban ferme les connections de tous les clients de pseudo toto
    *!start commence la parti 
"""

# VARIABLES GLOBALES
is_started = False  # Variable pour indiquer si le serveur a été démarré avec !start
accepting_connections = True  # Indique si le serveur accepte de nouvelles connexions 
serversocket = None    # socket d'écoute
pseudo_of_fileno = {}  # dictionnaire socket.fileno -> pseudo
socket_of_fileno = {}  # dictionnaire socket.fileno -> socket
clients_info = {} # Variable globale pour stocker les informations sur chaque client

def init():    #Installe la socket d'écoute
    global serversocket, accepting_connections
    serversocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serversocket.bind((HOST, PORT))
    serversocket.listen()
    print(f'Serveur lancé sur le port {PORT}')

def signal_handler(signum, frame): #Gère le signal SIGINT (Ctrl+C) pour arrêter le serveur
    print("Fermeture du serveur.")
    # Fermer toutes les connexions et arrêter le serveur proprement
    for s in socketlist():
        close(s, notify=False)
    if serversocket:
        serversocket.close()
    exit()


# État des clients
vivant = "vivant"
crashed = "crashed"
MORT = "mort"

def register(s):    #enregistre une nouvelle socket de service
    global pseudo_of_fileno, socket_of_fileno, clients_info
    pseudo = s.recv(MAXBYTES).decode('utf-8')
    fileno = s.fileno()
    motd = mots_client.format(",".join(pseudo_of_fileno.values()))
    s.send(motd.encode('utf-8'))
    pseudo_of_fileno[fileno] = pseudo
    socket_of_fileno[fileno] = s
    # Enregistrer le client dans clients_info avec son état initial
    clients_info[pseudo] = {"état": vivant}

def unregister(s):     #Efface des listes une socket
    global pseudo_of_fileno, socket_of_fileno, clients_info
    # Initialisez fileno correctement avant de l'utiliser
    fileno = s.fileno()
    pseudo = pseudo_of_fileno.pop(fileno, None)
    if pseudo:
        socket_of_fileno.pop(fileno, None)
        # Mettre à jour l'état du client dans clients_info
        if pseudo in clients_info:
            clients_info[pseudo]["état"] = "crashed"


def nb_open():    #renvoie le nombre de connections ouvertes
    global pseudo_of_fileno
    return len(pseudo_of_fileno)

def socketlist(): #renvoie la liste de toutes les sockets de service
    global socket_of_fileno
    return list(socket_of_fileno.values())

def actives():     #renvoie une liste comprenant la socket d'écoute
    global serversocket
    L = socketlist() + [serversocket, 0]
    res, _, _ = select.select(L,[],[])
    return res

def sockets_of_pseudo(pseudo):      #renvoie la liste des sockets de service associées au pseudo
    global pseudo_of_fileno, socket_of_fileno
    res = []
    for fd,pseudo2 in pseudo_of_fileno.items():
        if pseudo == pseudo2 : 
            res.append(socket_of_fileno[fd])
    return res

def buplicmsg(sender,msg,omit=None): #envoie un message à tous les clients
    msg = "[{}] {}".format(sender, msg).encode('utf-8')
    for s in socketlist():
        if s != omit:
            s.send(msg)


def send(sender,dest,msg):#envoie un message à tous les clients de pseudo dest
    msg = "[{}] {}".format(sender, msg).encode('utf-8')
    for s in sockets_of_pseudo(dest):
        s.send(msg)

def accept():      #accepte une nouvelle connection
    
    global pseudo_of_fileno, serversocket
    global accepting_connections, serversocket
    if not accepting_connections:
        # Si le serveur n'accepte plus de nouvelles connexions, ne rien faire
        return
    s, (addr, port) = serversocket.accept()
    print("nouvelle connection depuis %s sur le port %d..." % (addr, port))
    register(s)
    pseudo = pseudo_of_fileno[s.fileno()]
    buplicmsg('serveur','nouvel arrivant : ' + pseudo+'\n',omit=s)

def close(s,notify=True,cause=None):   #ferme la connection associée à la socket de service s
    pseudo = pseudo_of_fileno[s.fileno()]
    unregister(s)
    s.close()
    print('fermeture connection '+pseudo)
     # Mettre à jour l'état du client dans clients_info selon la cause de la fermeture
    if pseudo in clients_info:
        if cause == "ban":
            clients_info[pseudo]["état"] = "mort"
        else:
           
            clients_info[pseudo]["état"] = "crashed"
        buplicmsg('serveur','départ de '+pseudo+'\n')
    if notify:
        buplicmsg('serveur', f"Départ de {pseudo} ({clients_info[pseudo]['état']})\n")


def treat_client(s):  #Lit les données du client et les traite
    global pseudo_of_fileno, is_started
    sender = pseudo_of_fileno[s.fileno()]
    data = s.recv(MAXBYTES).decode('utf-8')
    
    # Afficher le message reçu en direct dans le terminal
    print(f"[{sender}]: {data}")

    if len(data) == 0:
        close(s)
        return

    if not is_started:
        # Si le serveur n'est pas encore prêt, informer le client
        s.send("Le parti n'a pas enceur commencé . Veuillez attendre le !start.\n".encode('utf-8'))
        return
   
    # Traitement des commandes des clients si le serveur est prêt
    if data.startswith('!list'):
        # Préparer la liste de tous les clients et leur état
        liste_clients = []
        for pseudo, info in clients_info.items():
            état = info["état"]
            liste_clients.append(f"{pseudo} ({état})")
        msg = f"Liste des clients : {', '.join(liste_clients)}\n"
        s.send(msg.encode('utf-8'))
        return
    
    # Vérifiez si la commande est @Admin
    if data.startswith('@Admin '):
        msg_to_server = data[len('@Admin '):].strip()
        print(f"Message privé à l'admin de {sender}: {msg_to_server}")
        return
    
    # Traitement des messages privés à plusieurs personnes ou à tous les clients
    if data.startswith('@'):
        Symbols = data.split()
        if Symbols[0] == '@tous':
            # Extraire le message après @tous
            message = ' '.join(Symbols[1:])
            buplicmsg(sender, message)
            print(f"Message à tous envoyé par {sender}: {message}")
            return
         # traiter les messages privés à plusieurs personnes
        pseudos = []
        for symbol in Symbols:
            if symbol.startswith('@'):
                pseudos.append(symbol[1:])  
            else:
                break
        
        # Rejoindre les mots restants pour former le message
        message_index = len(pseudos)
        message = ' '.join(Symbols[message_index:])

        # Envoyer le message privé à chaque pseudo
        for pseudo in pseudos:
            send(sender, pseudo, message)
            print(f"Message privé envoyé à {pseudo}: {message}")
        return

    # Traiter les autres types de commandes si le message ne contient pas de destinataire
    if data[0] != '@':
        data = '@tous ' + data

    # Traitez la commande comme d'habitude
    dst, _, msg = data[1:].partition(' ')
    if dst == 'tous':
        buplicmsg(sender, msg)
    else:
        send(sender, dst, msg)
   
def treat_command():    #Traite les commandes de l'administrateur du serveur.
    global is_started, accepting_connections, serversocket
    cmd = os.read(0, MAXBYTES).decode('utf-8').strip()
    print(f"Commande reçue : {cmd}")

    # Traiter la commande !start
    if cmd == '!start':
        is_started = True
        buplicmsg('serveur', "c'est parti! Vous pouvez commencer à envoyer des commandes.")

    # Traiter les commandes de diffusion générale @tous BLABLA
    elif cmd.startswith('@tous '):
        _, _, msg = cmd.partition(' ')
        buplicmsg('serveur', msg)

    # Traiter les commandes @PSEUDO !ban
    elif cmd.startswith('@') and ' !ban' in cmd:
        Symbols = cmd.split()
        pseudo = Symbols[0][1:]  
        command = Symbols[1]  

        # Vérifier si la commande est bien !ban
        if command == '!ban':
            # Vérifier si le pseudo existe dans clients_info
            if pseudo in clients_info:
                clients_info[pseudo]["état"] = "mort"
                # Fermer les connexions des clients bannis
                for s in sockets_of_pseudo(pseudo):
                    close(s, notify=False, cause="ban")
                    print(f"Client {pseudo} a été banni.")
            else:
                print(f"Le pseudo {pseudo} n'existe pas.")

    # Traiter les messages privés 
    elif cmd.startswith('@'):
        Symbols = cmd.split()
        pseudos = []
        for symbol in Symbols:
            if symbol.startswith('@'):
                pseudos.append(symbol[1:])
            else:
                break

        # Rejoindre les mots restants pour former le message
        message_index = len(pseudos)
        message = ' '.join(Symbols[message_index:])

        for pseudo in pseudos:
            send('serveur', pseudo, message)
            print(f"Message privé envoyé à {pseudo}: {message}")
    
    elif cmd.startswith('!list'):
        # Préparer la liste de tous les clients et leur état
        liste_clients = []
        for pseudo, info in clients_info.items():
            état = info["état"]
            liste_clients.append(f"{pseudo} ({état})")
        msg = f"Liste des clients : {', '.join(liste_clients)}\n"
        os.write(1, msg.encode('utf-8'))
    else:
        os.write(1, 'Commande non reconnue\n'.encode('utf-8'))


def exit():    #sortie de programme
    global serversocket
    # Fermer la socket d'écoute 
    if serversocket is not None:
        serversocket.close()
        print("Serveur fermé.")
    sys.exit(0)


# Code pour configurer la gestion des signaux
signal.signal(signal.SIGINT, signal_handler)  
signal.signal(signal.SIGTERM, signal_handler)  

def main_loop():    #Boucle principale
    global serversocket, accepting_connections
    first = True
    while first or nb_open() > 0:
        first = False
        
        # Préparez la liste des sockets à surveiller
        sockets_to_watch = socketlist()  
        if serversocket:
             sockets_to_watch.append(serversocket)
        
        sockets_to_watch.append(0)

        # Utilisez select pour surveiller les sockets et stdin
        res, _, _ = select.select(sockets_to_watch, [], [])
        
        for s in res:
            if s == serversocket:
                accept()
            elif s == 0:
                treat_command()
            else:
                treat_client(s)

if __name__ == '__main__':
    init()
    print(mots_serveur)
    # Configurez la gestion des signaux 
    signal.signal(signal.SIGINT, signal_handler)  
    signal.signal(signal.SIGTERM, signal_handler)  
    main_loop()
    exit()