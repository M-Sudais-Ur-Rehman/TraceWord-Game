import socket
from _thread import *
import sys

clientNumber = 0
words = ['muscle', 'cat']
word_index = 0  # NEW: to keep track of which word to use next
games = []

class Game:
    def __init__(self, word, num_players_requested):
        self.word = word
        self.gameString = "_" * len(word)
        self.incorrectGuesses = 0
        self.incorrectLetters = []
        self.correctGuesses = {1: 0, 2: 0}
        self.turn = 1
        self.lock = allocate_lock()
        self.full = (num_players_requested == 1)

    def getStatus(self):
        if self.incorrectGuesses >= 6:
            return 'lose'
        elif '_' not in self.gameString:
            return 'complete'
        else:
            return ''

    def guess(self, letter, player):
        if letter not in self.word or letter in self.gameString or letter in self.incorrectLetters:
            self.incorrectGuesses += 1
            if letter not in self.incorrectLetters:
                self.incorrectLetters.append(letter)
            return 'Incorrect!'
        else:
            count = 0
            gameString = list(self.gameString)
            for i in range(len(self.word)):
                if self.word[i] == letter:
                    gameString[i] = letter
                    count += 1
            self.gameString = ''.join(gameString)
            self.correctGuesses[player] += count
            return 'Correct!'

    def changeTurn(self):
        self.turn = 2 if self.turn == 1 else 1

def Main():
    global clientNumber, words

    ip = '127.0.0.1'
    if len(sys.argv) < 2:
        print("Please enter the PORT number ")
        sys.exit()
    port = int(sys.argv[1])

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    print('Server running on Host ' + ip + '| Port ' + str(port))

    try:
        s.bind((ip, port))
    except socket.error as e:
        print(str(e))
    s.listen(6)

    while True:
        c, addr = s.accept()
        clientNumber += 1
        print("Connection " + str(clientNumber) + " established from: " + str(addr))
        start_new_thread(clientThread, (c,))

def getGame(num_players_requested):
    global word_index  # NEW: global tracker for word cycling

    if num_players_requested == 2:
        for game in games:
            if not game.full:
                game.full = True
                return (game, 2)

    if len(games) < 3:
        word = words[word_index]  # use word from list
        word_index = (word_index + 1) % len(words)  # loop through list
        game = Game(word, num_players_requested)
        games.append(game)
        return (game, 1)
    else:
        return -1

def clientThread(c):
    global clientNumber

    twoPlayerSignal = c.recv(1024).decode('utf-8')

    if twoPlayerSignal == '2':
        x = getGame(2)
        if x == -1:
            send(c, 'server-overloaded')
        else:
            game, player = x
            send(c, 'Waiting for other player!')
            while not game.full:
                continue
            send(c, 'Game starting!')
            twoPlayerGame(c, player, game)
    else:
        x = getGame(1)
        if x == -1:
            send(c, 'server-overloaded')
        else:
            game, player = x
            onePlayerGame(c, game)

def send(c, msg):
    packet = bytes([len(msg)]) + bytes(msg, 'utf8')
    c.send(packet)

def send_game_control_packet(c, game):
    msgFlag = bytes([0])
    data = bytes(game.gameString + ''.join(game.incorrectLetters), 'utf8')
    gamePacket = msgFlag + bytes([len(game.word)]) + bytes([game.incorrectGuesses]) + data
    c.send(gamePacket)

def twoPlayerGame(c, player, game):
    global clientNumber

    while True:
        while game.turn != player:
            continue
        game.lock.acquire()

        status = game.getStatus()
        if status == 'lose':
            send_game_control_packet(c, game)
            send(c, "You Lose :(")
            send(c, "Game Over!")
            game.changeTurn()
            game.lock.release()
            break
        elif status == 'complete':
            send_game_control_packet(c, game)
            p1, p2 = game.correctGuesses[1], game.correctGuesses[2]
            if p1 == p2:
                result = "Draw!"
            elif game.correctGuesses[player] > game.correctGuesses[3 - player]:
                result = "You Win!"
            else:
                result = "You Lose :("
            send(c, result)
            send(c, "Game Over!")
            game.changeTurn()
            game.lock.release()
            break

        send(c, 'Your Turn!')
        send_game_control_packet(c, game)

        rcvd = c.recv(1024)
        letterGuessed = bytes([rcvd[1]]).decode('utf-8')

        send(c, game.guess(letterGuessed, player))
        send(c, "Waiting on other player...")
        game.changeTurn()
        game.lock.release()

    if game in games:
        games.remove(game)
    c.close()
    clientNumber -= 1

def onePlayerGame(c, game):
    global clientNumber

    while True:
        send_game_control_packet(c, game)

        rcvd = c.recv(1024)
        letterGuessed = bytes([rcvd[1]]).decode('utf-8')

        send(c, game.guess(letterGuessed, 1))

        status = game.getStatus()
        if status == 'lose':
            send_game_control_packet(c, game)
            send(c, "You Lose :(")
            send(c, "Game Over!")
            break
        elif status == 'complete':
            send_game_control_packet(c, game)
            send(c, "You Win!")
            send(c, "Game Over!")
            break

    games.remove(game)
    c.close()
    clientNumber -= 1

if __name__ == '__main__':
    Main()
