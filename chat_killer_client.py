#!/usr/bin/env python3

import os, socket, sys, select

MAXBYTES = 4096

def connect(): #connect au server
   
    if len(sys.argv) != 3:
        print('Usage:', sys.argv[0], 'hôte port')
        sys.exit(1)
    HOST = sys.argv[1]
    PORT = int(sys.argv[2])
    sockaddr = (HOST, PORT)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # IPv4, TCP
    s.connect(sockaddr)
    print('Connecté à', sockaddr)
    return s

def main_loop(s): #boucle prancipale 
    
    fd = s.fileno()
    
    # Demander le pseudo après la connexion
    pseudo = input("Entrez votre pseudo : ")
    s.send(pseudo.encode('utf-8'))

    # Recevoir le message de bienvenue du serveur
    mots = s.recv(MAXBYTES).decode('utf-8')
    print(mots)
    
    # Boucle principale
    while True:
        # select pour surveiller les entrées (clavier et socket)
        l, _, _ = select.select([0, fd], [], [])
        if l[0] == 0:
            # Lecture au clavier disponible
            line = os.read(0, MAXBYTES)
            if len(line) == 0:
                # Arrête l'envoi de données si l'utilisateur ferme l'entrée
                s.shutdown(socket.SHUT_WR)
                break
            s.send(line)
        else:
            # Lecture disponible sur la socket
            data = s.recv(MAXBYTES)
            if len(data) == 0:
                break
            os.write(1, data)

if __name__ == '__main__':
    s = connect()
    try:
        main_loop(s)
    except KeyboardInterrupt:
        pass
    s.close()
