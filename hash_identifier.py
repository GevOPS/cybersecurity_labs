import re

def ինչ_hash_է(hash_string):
    """Հետաքրքրասեր ֆունկցիա, որը կասի թե ինչ տեսակի hash է։"""
    
    patterns = {
        r'^[a-f0-9]{32}$': 'MD5 (128 բիթ)',
        r'^[A-F0-9]{32}$': 'MD5 (128 բիթ, մեծատառ)',
        r'^[a-f0-9]{40}$': 'SHA-1 (160 բիթ)',
        r'^[a-f0-9]{64}$': 'SHA-256 (256 բիթ)',
        r'^[a-f0-9]{128}$': 'SHA-512 (512 բիթ)',
        r'^\$2[ay]\$\d{2}\$[./A-Za-z0-9]{53}$': 'bcrypt',
        r'^\$1\$[./0-9A-Za-z]{8}\$[./0-9A-Za-z]{22}$': 'MD5 (Unix crypt)',
        r'^[a-f0-9]{16}$': 'MySQL 3.x (16 բայթ)',
        r'^\*[a-f0-9]{40}$': 'MySQL 4.1+ (SHA-1)',
        r'^[a-fA-F0-9]{32}$': 'NTLM (Windows)',
        r'^\$5\$[./0-9A-Za-z]{16}\$[./0-9A-Za-z]{43}$': 'SHA-256 (Unix)',
        r'^\$6\$[./0-9A-Za-z]{16}\$[./0-9A-Za-z]{86}$': 'SHA-512 (Unix)',
    }
    
    for pattern, hash_type in patterns.items():
        if re.match(pattern, hash_string):
            return hash_type
    
    return "Չեմ ճանաչում այս hash-ը 😕"

def ցուցադրել_օրինակներ():
    """Ցուցադրել տարբեր hash-երի օրինակներ"""
    օրինակներ = {
        "MD5": "5f4dcc3b5aa765d61d8327deb882cf99",
        "SHA-1": "a94a8fe5ccb19ba61c4c0873d391e987982fbbd3",
        "SHA-256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        "bcrypt": "$2y$10$N9qo8uLOickgx2ZMRZoMyeMR5Zb6C6GHLB6YgtFfKZPqJ1L2W5cW6"
    }
    
    print("\n📚 Օրինակներ hash-երի:")
    print("-" * 50)
    for name, value in օրինակներ.items():
        print(f"{name}: {value[:30]}...")
    print("-" * 50)

def ինտերակտիվ_ռեժիմ():
    """Ինտերակտիվ ռեժիմ hash-երը ճանաչելու համար"""
    print("🔐 Hash Ճանաչողի Ինտերակտիվ Ռեժիմ")
    print("=" * 60)
    print("Հրամաններ:")
    print("  • Մուտքագրեք hash - վերլուծելու համար")
    print("  • 'օրինակներ' - ցուցադրել օրինակներ")
    print("  • 'exit' կամ 'q' - ելք")
    print("=" * 60)
    
    while True:
        hash_input = input("\n✏️  Մուտքագրեք hash կամ հրաման: ").strip()
        
        if hash_input.lower() in ['exit', 'ելք', 'quit', 'q']:
            print("\n👋 Ցտեսություն! Մնաք բարև!")
            break
        
        if hash_input.lower() in ['օրինակներ', 'օր', 'examples']:
            ցուցադրել_օրինակներ()
            continue
        
        if not hash_input:
            print("⚠️  Խնդրում եմ մուտքագրեք hash կամ հրաման")
            continue
        
        # Վերլուծել hash-ը
        result = ինչ_hash_է(hash_input)
        
        print(f"\n📊 Վերլուծության արդյունքներ:")
        print(f"   🔍 Մուտքագրված hash: {hash_input[:50]}{'...' if len(hash_input) > 50 else ''}")
        print(f"   📏 Երկարություն: {len(hash_input)} նիշ")
        print(f"   🏷️  Տեսակ: {result}")
        print(f"   {'✅' if result != 'Չեմ ճանաչում այս hash-ը 😕' else '❌'} {'Ճանաչված' if result != 'Չեմ ճանաչում այս hash-ը 😕' else 'Չճանաչված'}")
        print("-" * 60)

if __name__ == "__main__":
    ինտերակտիվ_ռեժիմ()