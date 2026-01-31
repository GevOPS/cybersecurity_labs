import hashlib
import itertools
import string
import threading
import queue
import time
import os
import sqlite3
import pickle
import gzip
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from functools import lru_cache
from typing import Optional, Dict, List, Tuple, Generator, Set
import argparse
import sys
from datetime import datetime

# Rainbow Table Implementation
class RainbowTable:
    def __init__(self, db_path: str = "rainbow.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Ստեղծում է Rainbow Table-ի համար նախատեսված բազան"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS rainbow_chains (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_text TEXT NOT NULL,
                end_hash TEXT NOT NULL,
                chain_length INTEGER NOT NULL,
                algorithm TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_end_hash ON rainbow_chains(end_hash)
        ''')
        conn.commit()
        conn.close()
    
    def reduction_function(self, hash_value: str, position: int, length: int = 6) -> str:
        """Reduction ֆունկցիա rainbow table-ի համար"""
        # Հեշը թվի վերածելը և պարզ տեքստի
        numeric_hash = int(hash_value[:8], 16)
        result = []
        charset = string.ascii_lowercase + string.digits
        
        for i in range(length):
            numeric_hash = (numeric_hash * position + i) % len(charset)
            result.append(charset[numeric_hash % len(charset)])
        
        return ''.join(result)
    
    def generate_chain(self, start_text: str, chain_length: int, 
                      hash_func, algorithm: str) -> Tuple[str, str]:
        """Գեներացնում է մեկ chain rainbow table-ի համար"""
        current_text = start_text
        
        for i in range(chain_length):
            # 1. Հեշավորում
            hash_value = hash_func(current_text.encode()).hexdigest()
            
            # 2. Reduction (բացառությամբ վերջին քայլի)
            if i < chain_length - 1:
                current_text = self.reduction_function(hash_value, i)
        
        return start_text, hash_value  # վերադարձնում է սկիզբը և վերջի հեշը
    
    def generate_table(self, wordlist_path: str, algorithm: str = 'md5', 
                      chain_length: int = 1000, num_chains: int = 10000):
        """Գեներացնում է rainbow table"""
        print(f"[*] Սկսում եմ rainbow table-ի գեներացումը...")
        print(f"[*] Ալգորիթմ: {algorithm}")
        print(f"[*] Chain երկարություն: {chain_length}")
        print(f"[*] Chain-երի քանակ: {num_chains}")
        
        hash_func = get_hash_function(algorithm)
        if not hash_func:
            print(f"[❌] Անհայտ ալգորիթմ: {algorithm}")
            return
        
        # Կարդալ բառերը բառարանի ֆայլից
        try:
            with open(wordlist_path, 'r', encoding='utf-8', errors='ignore') as f:
                words = [line.strip() for line in f if line.strip()][:num_chains]
        except FileNotFoundError:
            print(f"[❌] Բառարանի ֆայլը չգտնվեց: {wordlist_path}")
            return
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        generated = 0
        for word in words:
            start_text, end_hash = self.generate_chain(word, chain_length, hash_func, algorithm)
            
            cursor.execute('''
                INSERT INTO rainbow_chains (start_text, end_hash, chain_length, algorithm)
                VALUES (?, ?, ?, ?)
            ''', (start_text, end_hash, chain_length, algorithm))
            
            generated += 1
            if generated % 100 == 0:
                print(f"[*] Ստեղծված chain-եր: {generated}/{len(words)}", end='\r')
        
        conn.commit()
        conn.close()
        print(f"\n[✅] Rainbow table-ը ստեղծված է: {generated} chain")
    
    def crack_with_rainbow(self, target_hash: str, algorithm: str = 'md5') -> Optional[str]:
        """Փորձում է վերծանել rainbow table-ի միջոցով"""
        print(f"[*] Փորձում եմ rainbow table-ի միջոցով...")
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Փնտրել վերջի հեշը
        cursor.execute('''
            SELECT start_text, chain_length FROM rainbow_chains 
            WHERE end_hash = ? AND algorithm = ?
        ''', (target_hash, algorithm))
        
        result = cursor.fetchone()
        
        if result:
            start_text, chain_length = result
            
            # Գտնել chain-ում
            hash_func = get_hash_function(algorithm)
            current_text = start_text
            
            for i in range(chain_length):
                hash_value = hash_func(current_text.encode()).hexdigest()
                
                if hash_value == target_hash:
                    conn.close()
                    return current_text
                
                # Reduction (բացառությամբ վերջին քայլի)
                if i < chain_length - 1:
                    current_text = self.reduction_function(hash_value, i)
        
        conn.close()
        return None

# Hash Functions Dictionary
HASH_FUNCTIONS = {
    'md5': hashlib.md5,
    'sha1': hashlib.sha1,
    'sha224': hashlib.sha224,
    'sha256': hashlib.sha256,
    'sha384': hashlib.sha384,
    'sha512': hashlib.sha512,
    'sha3_224': hashlib.sha3_224,
    'sha3_256': hashlib.sha3_256,
    'sha3_384': hashlib.sha3_384,
    'sha3_512': hashlib.sha3_512,
    'blake2b': hashlib.blake2b,
    'blake2s': hashlib.blake2s,
}

# Salt Support
def hash_with_salt(text: str, salt: str, algorithm: str = 'md5') -> str:
    """Հեշավորում է տեքստը salt-ով"""
    hash_func = get_hash_function(algorithm)
    if not hash_func:
        raise ValueError(f"Անհայտ ալգորիթմ: {algorithm}")
    
    # Salt-ի ավելացում (կարող եք փոխել համակցման եղանակը)
    salted_text = salt + text + salt
    return hash_func(salted_text.encode()).hexdigest()

# Brute Force Attack
class BruteForceCracker:
    def __init__(self, max_workers: int = 4):
        self.max_workers = max_workers
        self.found = threading.Event()
        self.result_queue = queue.Queue()
    
    def brute_force_worker(self, charset: str, length: int, 
                          target_hash: str, hash_func, 
                          start_index: int, end_index: int):
        """Worker thread brute force-ի համար"""
        total_combinations = len(charset) ** length
        
        for idx in range(start_index, end_index):
            if self.found.is_set():
                return
            
            # Ստեղծել համակցություն
            combination = self.index_to_combination(idx, charset, length)
            
            # Հաշվել հեշը
            hashed = hash_func(combination.encode()).hexdigest()
            
            # Ստուգել
            if hashed == target_hash:
                self.result_queue.put(combination)
                self.found.set()
                return
            
            # Առաջընթացի հաշվարկ
            if idx % 1000 == 0:
                progress = (idx - start_index) / (end_index - start_index) * 100
                sys.stdout.write(f"\r[*] Brute Force: {progress:.1f}%  ")
                sys.stdout.flush()
    
    def index_to_combination(self, index: int, charset: str, length: int) -> str:
        """Թվային ինդեքսը տեքստի վերածելը"""
        result = []
        charset_len = len(charset)
        
        for _ in range(length):
            result.append(charset[index % charset_len])
            index //= charset_len
        
        return ''.join(result)
    
    def crack_brute_force(self, target_hash: str, hash_type: str = 'md5',
                         max_length: int = 6, 
                         charset: str = string.ascii_lowercase + string.digits):
        """Բոլոր հնարավոր համակցությունների փորձարկում"""
        print(f"\n[*] Սկսում եմ Brute Force հարձակում...")
        print(f"[*] Ալգորիթմ: {hash_type}")
        print(f"[*] Առավելագույն երկարություն: {max_length}")
        print(f"[*] Կերպարների հավաքածու: {charset[:20]}...")
        
        hash_func = get_hash_function(hash_type)
        if not hash_func:
            print(f"[❌] Անհայտ ալգորիթմ: {hash_type}")
            return None
        
        threads = []
        
        for length in range(1, max_length + 1):
            if self.found.is_set():
                break
            
            print(f"\n[*] Փորձարկում երկարությամբ {length}...")
            total_combinations = len(charset) ** length
            
            # Բաժանել աշխատանքը thread-ների միջև
            chunk_size = total_combinations // self.max_workers
            
            for i in range(self.max_workers):
                start_idx = i * chunk_size
                end_idx = start_idx + chunk_size if i < self.max_workers - 1 else total_combinations
                
                thread = threading.Thread(
                    target=self.brute_force_worker,
                    args=(charset, length, target_hash, hash_func, start_idx, end_idx)
                )
                threads.append(thread)
                thread.start()
            
            # Սպասել բոլոր thread-ներին
            for thread in threads:
                thread.join()
            
            # Ստուգել արդյունքը
            if not self.result_queue.empty():
                result = self.result_queue.get()
                print(f"\n[✅] Գտնվել է brute force-ի միջոցով: {result}")
                return result
        
        print(f"\n[❌] Brute Force-ը չգտավ համընկնում")
        return None

# Multithreading Dictionary Attack
class MultithreadedDictionaryCracker:
    def __init__(self, num_threads: int = 8):
        self.num_threads = num_threads
        self.found_event = threading.Event()
        self.result_queue = queue.Queue()
    
    def dictionary_worker(self, word_queue, target_hash: str, hash_func, 
                         algorithm: str, salt: Optional[str] = None):
        """Worker thread բառարանային հարձակման համար"""
        while not word_queue.empty() and not self.found_event.is_set():
            try:
                word = word_queue.get_nowait()
                
                # Փորձարկել տարբեր տարբերակներ
                variations = self.generate_variations(word)
                
                for variant in variations:
                    if self.found_event.is_set():
                        return
                    
                    # Հեշավորել (salt-ով կամ առանց)
                    if salt:
                        hashed = hash_with_salt(variant, salt, algorithm)
                    else:
                        hashed = hash_func(variant.encode()).hexdigest()
                    
                    # Ստուգել
                    if hashed == target_hash:
                        self.result_queue.put(variant)
                        self.found_event.set()
                        return
                        
            except queue.Empty:
                break
            except Exception as e:
                print(f"[!] Worker սխալ: {e}")
    
    def generate_variations(self, word: str) -> Generator[str, None, None]:
        """Ստեղծում է տեքստի տարբեր տարբերակներ"""
        # Հիմնական տարբերակներ
        variations = [
            word,
            word.lower(),
            word.upper(),
            word.capitalize(),
            word.title(),
        ]
        
        # Թվային վերջավորություններ
        for i in range(100):
            variations.append(word + str(i))
            variations.append(word.lower() + str(i))
        
        # Հատուկ կերպարներ
        special_chars = ['!', '@', '#', '$', '%', '^', '&', '*']
        for char in special_chars[:3]:
            variations.append(word + char)
            variations.append(char + word)
        
        for variation in variations:
            yield variation
    
    def crack(self, target_hash: str, wordlist_path: str, 
             hash_type: str = 'md5', salt: Optional[str] = None) -> Optional[str]:
        """Բազմահոսք բառարանային հարձակում"""
        print(f"\n[*] Սկսում եմ բազմահոսք բառարանային հարձակում...")
        print(f"[*] Thread-ների քանակ: {self.num_threads}")
        print(f"[*] Ալգորիթմ: {hash_type}")
        if salt:
            print(f"[*] Salt: {salt}")
        
        hash_func = get_hash_function(hash_type)
        if not hash_func:
            print(f"[❌] Անհայտ ալգորիթմ: {hash_type}")
            return None
        
        # Ստեղծել բառերի հերթ
        word_queue = queue.Queue()
        try:
            with open(wordlist_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    word = line.strip()
                    if word:
                        word_queue.put(word)
        except FileNotFoundError:
            print(f"[❌] Բառարանի ֆայլը չգտնվեց: {wordlist_path}")
            return None
        
        print(f"[*] Բառերի ընդհանուր քանակ: {word_queue.qsize()}")
        
        # Սկսել worker thread-ները
        threads = []
        for i in range(self.num_threads):
            thread = threading.Thread(
                target=self.dictionary_worker,
                args=(word_queue, target_hash, hash_func, hash_type, salt),
                name=f"Worker-{i}"
            )
            threads.append(thread)
            thread.start()
        
        # Սպասել բոլոր thread-ներին
        for thread in threads:
            thread.join()
        
        # Ստուգել արդյունքը
        if not self.result_queue.empty():
            result = self.result_queue.get()
            print(f"\n[✅] Գտնվել է բազմահոսք հարձակման միջոցով: {result}")
            return result
        
        print(f"\n[❌] Բազմահոսք հարձակումը չգտավ համընկնում")
        return None

# Advanced Hash Cracker with all features
class AdvancedHashCracker:
    def __init__(self):
        self.rainbow_table = RainbowTable()
        self.brute_force = BruteForceCracker()
        self.multithreaded = MultithreadedDictionaryCracker()
        self.cache = {}  # Քեշ արդեն ստուգված հեշերի համար
        
    @lru_cache(maxsize=1000)
    def get_hash_function(self, algorithm: str):
        """Ստանալ հեշավորման ֆունկցիան"""
        return HASH_FUNCTIONS.get(algorithm.lower())
    
    def identify_hash_type(self, hash_value: str) -> List[str]:
        """Փորձում է նույնացնել հեշի տեսակը երկարությամբ"""
        hash_length = len(hash_value)
        hash_type_map = {
            32: ['md5'],
            40: ['sha1'],
            56: ['sha224', 'sha3_224'],
            64: ['sha256', 'sha3_256'],
            96: ['sha384', 'sha3_384'],
            128: ['sha512', 'sha3_512']
        }
        
        return hash_type_map.get(hash_length, ['md5', 'sha1'])
    
    def benchmark_speed(self, algorithm: str = 'md5', iterations: int = 100000) -> float:
        """Արագության թեստավորում"""
        import timeit
        
        test_text = "benchmark_test_password_123"
        hash_func = self.get_hash_function(algorithm)
        
        if not hash_func:
            return float('inf')
        
        def hash_operation():
            hash_func(test_text.encode()).hexdigest()
        
        time_taken = timeit.timeit(hash_operation, number=iterations)
        hashes_per_second = iterations / time_taken
        
        print(f"\n[*] Benchmark արդյունքներ {algorithm}:")
        print(f"    Ժամանակ: {time_taken:.2f} վայրկյան")
        print(f"    Արագություն: {hashes_per_second:,.0f} հեշ/վայրկյան")
        
        return hashes_per_second
    
    def crack_hash(self, target_hash: str, 
                  wordlist_path: Optional[str] = None,
                  hash_type: Optional[str] = None,
                  attack_types: List[str] = None,
                  salt: Optional[str] = None,
                  max_brute_length: int = 6,
                  charset: str = string.ascii_lowercase + string.digits + string.ascii_uppercase,
                  num_threads: int = 8) -> Optional[str]:
        """Հիմնական ֆունկցիա հեշի վերծանման համար"""
        
        print("=" * 70)
        print("ՀԵՂԻՆԱԿ ՀԵՇ ՎԵՐԾԱՆՈՒՄ (ADVANCED HASH CRACKER)")
        print("=" * 70)
        
        # 1. Հեշի տեսակի նույնացում (եթե տրված չէ)
        if not hash_type:
            possible_types = self.identify_hash_type(target_hash)
            print(f"[*] Հնարավոր հեշի տեսակներ՝ հիմնվելով երկարության վրա: {', '.join(possible_types)}")
            hash_type = possible_types[0]
            print(f"[*] Օգտագործելու եմ: {hash_type}")
        
        # 2. Attack տեսակների սահմանում
        if not attack_types:
            attack_types = ['rainbow', 'dictionary', 'bruteforce']
        
        # 3. Քեշի ստուգում
        cache_key = f"{target_hash}_{hash_type}_{salt}"
        if cache_key in self.cache:
            print(f"[*] Գտնվել է քեշում: {self.cache[cache_key]}")
            return self.cache[cache_key]
        
        # 4. Benchmark
        print("\n[*] Կատարում եմ արագության թեստ...")
        speed = self.benchmark_speed(hash_type)
        
        # 5. Հերթական հարձակումները
        result = None
        
        # Rainbow Table Attack
        if 'rainbow' in attack_types and result is None:
            print("\n" + "-" * 50)
            print("[*] ՓՈՐՁԱՐԿՈՒՄ ԵՄ RAINBOW TABLE ՀԱՐՁԱԿՈՎ")
            print("-" * 50)
            result = self.rainbow_table.crack_with_rainbow(target_hash, hash_type)
        
        # Multithreaded Dictionary Attack
        if 'dictionary' in attack_types and result is None and wordlist_path:
            print("\n" + "-" * 50)
            print("[*] ՓՈՐՋԱՐԿՈՒՄ ԵՄ ԲԱԶՄԱՀՈՍՔ ԲԱՌԱՐԱՆԱՅԻՆ ՀԱՐՁԱԿՈՎ")
            print("-" * 50)
            self.multithreaded.num_threads = num_threads
            result = self.multithreaded.crack(target_hash, wordlist_path, hash_type, salt)
        
        # Brute Force Attack
        if 'bruteforce' in attack_types and result is None:
            print("\n" + "-" * 50)
            print("[*] ՓՈՐՋԱՐԿՈՒՄ ԵՄ BRUTE FORCE ՀԱՐՁԱԿՈՎ")
            print("-" * 50)
            self.brute_force.max_workers = num_threads
            result = self.brute_force.crack_brute_force(
                target_hash, hash_type, max_brute_length, charset
            )
        
        # 6. Արդյունք
        if result:
            print("\n" + "=" * 70)
            print(f"[🎉] ՀԵՇԸ ՎԵՐԾԱՆՎԵԼ Է!")
            print(f"[🔑] ՊԱՐԶ ՏԵՔՍՏԸ: {result}")
            print(f"[🔍] ՀԵՇԻ ՏԵՍԱԿԸ: {hash_type}")
            if salt:
                print(f"[🧂] SALT: {salt}")
            print("=" * 70)
            
            # Պահպանել քեշում
            self.cache[cache_key] = result
            return result
        else:
            print("\n" + "=" * 70)
            print("[💔] ՀԵՇԸ ՉՎԵՐԾԱՆՎԵԼ")
            print("[💡] ՓՈՐՁԵՔ.")
            print("    • Օգտագործել ավելի մեծ բառարան")
            print("    • Մեծացնել brute force երկարությունը")
            print("    • Ստեղծել rainbow table")
            print("    • Փորձել այլ հարձակման տեսակներ")
            print("=" * 70)
            return None
    
    def hash_string(self, text: str, algorithm: str = 'md5', 
                   salt: Optional[str] = None) -> str:
        """Տեքստի հեշավորում"""
        hash_func = self.get_hash_function(algorithm)
        if not hash_func:
            raise ValueError(f"Անհայտ ալգորիթմ: {algorithm}")
        
        if salt:
            return hash_with_salt(text, salt, algorithm)
        else:
            return hash_func(text.encode()).hexdigest()

# Helper Functions
def get_hash_function(algorithm: str):
    """Ստանալ հեշավորման ֆունկցիան"""
    return HASH_FUNCTIONS.get(algorithm.lower())

def create_custom_wordlist(min_len: int = 4, max_len: int = 8,
                          charset: str = string.ascii_lowercase + string.digits,
                          output_file: str = "custom_wordlist.txt"):
    """Ստեղծում է պարզ բառարան"""
    print(f"[*] Ստեղծում եմ բառարան...")
    
    with open(output_file, 'w', encoding='utf-8') as f:
        for length in range(min_len, max_len + 1):
            # Ստեղծել բոլոր համակցությունները
            for combination in itertools.product(charset, repeat=length):
                word = ''.join(combination)
                f.write(word + '\n')
    
    print(f"[✅] Բառարանը ստեղծված է: {output_file}")

def load_common_passwords() -> List[str]:
    """Բեռնում է ընդհանուր գաղտնաբառերի ցանկը"""
    common = [
        '123456', 'password', '12345678', 'qwerty', '123456789',
        '12345', '1234', '111111', '1234567', 'dragon',
        '123123', 'baseball', 'abc123', 'football', 'monkey',
        'letmein', '696969', 'shadow', 'master', '666666',
        'qwertyuiop', '123321', 'mustang', '1234567890',
        'michael', '654321', 'superman', '1qaz2wsx', '7777777',
        'fuckyou', '121212', '000000', 'qazwsx', '123qwe',
        'killer', 'trustno1', 'jordan', 'jennifer', 'zxcvbnm',
        'asdfgh', 'hunter', 'buster', 'soccer', 'harley',
        'batman', 'andrew', 'tigger', 'sunshine', 'iloveyou',
        'fuckme', '2000', 'charlie', 'robert', 'thomas',
        'hockey', 'ranger', 'daniel', 'starwars', 'klaster',
        '112233', 'george', 'asshole', 'computer', 'michelle',
        'jessica', 'pepper', '1111', 'zxcvbn', '555555',
        '11111111', '131313', 'freedom', '777777', 'pass',
        'fuck', 'maggie', '159753', 'aaaaaa', 'ginger',
        'princess', 'joshua', 'cheese', 'amanda', 'summer',
        'love', 'ashley', '6969', 'nicole', 'chelsea',
        'biteme', 'matthew', 'access', 'yankees', '987654321',
        'dallas', 'austin', 'thunder', 'taylor', 'matrix'
    ]
    return common

# Command Line Interface
def main():
    parser = argparse.ArgumentParser(
        description='ՀԵՂԻՆԱԿ ՀԵՇ ՎԵՐԾԱՆՈՒՄ - Բոլոր հարձակման տեսակների աջակցությամբ',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Օրինակներ:
  python %(prog)s -H 5f4dcc3b5aa765d61d8327deb882cf99 -w rockyou.txt
  python %(prog)s -H e10adc3949ba59abbe56e057f20f883e -a md5 --attack rainbow
  python %(prog)s -H 5f4dcc3b5aa765d61d8327deb882cf99 --bruteforce --max-length 5
  python %(prog)s --hash-string "password" --algorithm sha256
  python %(prog)s --generate-rainbow rockyou.txt --algorithm md5
  python %(prog)s -H e10adc3949ba59abbe56e057f20f883e -a md5 --attack all --no-rainbow
        '''
    )
    
    # Հիմնական արգումենտներ
    parser.add_argument('-H', '--hash', help='Վերծանման ենթակա հեշը')
    parser.add_argument('-w', '--wordlist', help='Բառարանի ֆայլի ճանապարհը')
    parser.add_argument('-a', '--algorithm', default='md5', 
                       help='Հեշի ալգորիթմը (md5, sha1, sha256, ...)')
    parser.add_argument('-s', '--salt', help='Salt հեշավորման համար')
    
    # Հարձակման տեսակներ
    parser.add_argument('--attack', default='all',
                       choices=['all', 'dictionary', 'bruteforce', 'rainbow'],
                       help='Հարձակման տեսակը')
    parser.add_argument('--no-rainbow', action='store_true', 
                       help='Չօգտագործել rainbow table')
    parser.add_argument('--no-dictionary', action='store_true',
                       help='Չօգտագործել բառարանային հարձակում')
    parser.add_argument('--no-bruteforce', action='store_true',
                       help='Չօգտագործել brute force')
    
    # Brute force կարգավորումներ
    parser.add_argument('--bruteforce', action='store_true',
                       help='Օգտագործել brute force հարձակում')
    parser.add_argument('--max-length', type=int, default=6,
                       help='Brute force-ի առավելագույն երկարություն')
    parser.add_argument('--charset', default=string.ascii_lowercase + string.digits,
                       help='Brute force-ի համար կերպարների հավաքածու')
    
    # Rainbow table կարգավորումներ
    parser.add_argument('--generate-rainbow', metavar='WORDLIST',
                       help='Ստեղծել rainbow table բառարանի ֆայլից')
    parser.add_argument('--chain-length', type=int, default=1000,
                       help='Rainbow table chain-ի երկարություն')
    parser.add_argument('--num-chains', type=int, default=10000,
                       help='Rainbow table chain-երի քանակ')
    
    # Մյուս կարգավորումներ
    parser.add_argument('--hash-string', help='Տեքստի հեշավորում')
    parser.add_argument('--threads', type=int, default=8,
                       help='Thread-ների քանակը')
    parser.add_argument('--benchmark', action='store_true',
                       help='Արագության թեստավորում')
    
    args = parser.parse_args()
    
    # Ստեղծել cracker օբյեկտ
    cracker = AdvancedHashCracker()
    
    # 1. Benchmark mode
    if args.benchmark:
        cracker.benchmark_speed(args.algorithm)
        return
    
    # 2. Hash string mode
    if args.hash_string:
        result = cracker.hash_string(args.hash_string, args.algorithm, args.salt)
        print(f"\n[{args.algorithm.upper()}] Հեշը: {result}")
        return
    
    # 3. Generate rainbow table
    if args.generate_rainbow:
        cracker.rainbow_table.generate_table(
            args.generate_rainbow,
            args.algorithm,
            args.chain_length,
            args.num_chains
        )
        return
    
    # 4. Crack hash mode
    if not args.hash:
        print("[❌] Խնդրում եմ տրամադրել հեշ (-H)")
        parser.print_help()
        return
    
    # Սահմանել հարձակման տեսակները
    attack_types = []
    
    if args.attack == 'all':
        if not args.no_rainbow:
            attack_types.append('rainbow')
        if not args.no_dictionary and args.wordlist:
            attack_types.append('dictionary')
        if not args.no_bruteforce or args.bruteforce:
            attack_types.append('bruteforce')
    else:
        attack_types.append(args.attack)
    
    # Կատարել վերծանում
    result = cracker.crack_hash(
        target_hash=args.hash,
        wordlist_path=args.wordlist,
        hash_type=args.algorithm,
        attack_types=attack_types,
        salt=args.salt,
        max_brute_length=args.max_length,
        charset=args.charset,
        num_threads=args.threads
    )
    
    if not result:
        sys.exit(1)

if __name__ == "__main__":
    print("\n" + "⚠" * 70)
    print("ՆԱԽԱԶԳՈՒՇԱՑՈՒՄ: Այս գործիքը միայն կրթական նպատակների և")
    print("թույլատրված թեստավորման համար է: Մի օգտագործեք առանց թույլտվության!")
    print("⚠" * 70 + "\n")
    
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[!] Ծրագիրը դադարեցված է օգտատիրոջ կողմից")
        sys.exit(0)
    except Exception as e:
        print(f"\n[❌] Կրիտիկական սխալ: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
