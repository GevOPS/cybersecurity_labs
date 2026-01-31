import paramiko
import csv
import time
import socket
import warnings
from datetime import datetime
import os
import sys

warnings.filterwarnings(action='ignore', module='paramiko')

class InteractiveSSHTester:
    def __init__(self):
        self.host = None
        self.port = 22
        self.timeout = 5
        self.csv_file = None
        self.username_column = 'username'
        self.password_column = 'password'
        self.results = []
        self.attempts = 0
        self.found_credentials = None
        self.start_time = None
        self.delay = 0.3
        self.max_attempts = None
        self.config_file = "ssh_tester_config.json"
        self.test_mode = 'single_user'  # 'single_user' կամ 'multi_user'
        
    def load_config(self):
        """Բեռնում է պահպանված կարգավորումները"""
        import json
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                print(f"📂 Գտնվել է պահպանված կոնֆիգուրացիա: {self.config_file}")
                
                use_saved = input("Օգտագործե՞լ պահպանված կարգավորումները (yes/no) [yes]: ").strip().lower()
                if use_saved in ['', 'yes', 'y', 'այո', 'ա']:
                    return config
            except Exception as e:
                print(f"⚠️  Սխալ կոնֆիգը կարդալու ժամանակ: {e}")
        return {}
    
    def save_config(self):
        """Պահպանում է ընթացիկ կարգավորումները"""
        import json
        try:
            config = {
                'last_csv': self.csv_file,
                'last_host': self.host,
                'last_port': self.port,
                'last_username_column': self.username_column,
                'last_password_column': self.password_column,
                'last_delay': self.delay,
                'last_test_mode': self.test_mode,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
    
    def get_inputs(self):
        """Ստանում է բոլոր մուտքերը օգտագործողից"""
        print("\n" + "="*60)
        print("SSH ԳԱՂՏՆԱԲԱՌԻ ՓՈՐՁԱՐԿԻՉ - INTERACTIVE")
        print("="*60)
        
        saved_config = self.load_config()
        
        # Հոսթի IP/Hostname
        default_host = saved_config.get('last_host', '')
        host_input = input(f"\n🎯 Մուտքագրեք հոսթի IP կամ hostname [{default_host}]: ").strip()
        self.host = host_input if host_input else default_host
        
        if not self.host:
            self.host = input("❌ Հոսթը պարտադիր է: Մուտքագրեք հոսթի IP կամ hostname: ").strip()
        
        # Պորտ
        default_port = saved_config.get('last_port', self.port)
        port_input = input(f"🔌 Մուտքագրեք SSH պորտը [{default_port}]: ").strip()
        self.port = int(port_input) if port_input else default_port
        
        # CSV ֆայլ
        default_csv = saved_config.get('last_csv', '')
        csv_files = [f for f in os.listdir('.') if f.lower().endswith('.csv')]
        
        if csv_files:
            print(f"\n📂 Գտնված CSV ֆայլեր ընթացիկ պանակում:")
            for i, csv_file in enumerate(csv_files[:10], 1):
                print(f"   {i}. {csv_file}")
            
            file_choice = input(f"\nԸնտրեք CSV ֆայլ (թիվ) կամ մուտքագրեք ճանապարհը [{default_csv}]: ").strip()
            
            if file_choice.isdigit():
                idx = int(file_choice) - 1
                if 0 <= idx < len(csv_files):
                    self.csv_file = csv_files[idx]
                    print(f"✅ Ընտրված է: {self.csv_file}")
                else:
                    self.csv_file = file_choice if file_choice else default_csv
            else:
                self.csv_file = file_choice if file_choice else default_csv
        else:
            csv_input = input(f"📁 Մուտքագրեք CSV ֆայլի ճանապարհը [{default_csv}]: ").strip()
            self.csv_file = csv_input if csv_input else default_csv
        
        # Ստուգում է ֆայլը
        if self.csv_file and not os.path.exists(self.csv_file):
            print(f"❌ Ֆայլը չի գտնվել: {self.csv_file}")
            create = input("Ցանկանու՞մ եք ստեղծել օրինակ CSV ֆայլ (yes/no): ").lower()
            if create in ['yes', 'y', 'ա', 'այո']:
                self.create_example_csv()
            else:
                while not (self.csv_file and os.path.exists(self.csv_file)):
                    self.csv_file = input("❌ Մուտքագրեք գոյություն ունեցող CSV ֆայլի ճանապարհը: ").strip()
        
        # Փորձարկման եղանակի ընտրություն
        print(f"\n🔧 ԸՆՏՐԵՔ ՓՈՐՁԱՐԿՄԱՆ ԵՂԱՆԱԿԸ:")
        print("   1. ✅ Մեկ օգտանուն - բոլոր գաղտնաբառեր (ավանդական)")
        print("   2. ✅ Բոլոր օգտանուն/գաղտնաբառ զույգեր CSV-ից (առաջարկվում է)")
        
        default_mode = saved_config.get('last_test_mode', 'multi_user')
        mode_input = input(f"\nԸնտրեք եղանակը (1 կամ 2) [{2 if default_mode == 'multi_user' else 1}]: ").strip()
        
        if mode_input == '1':
            self.test_mode = 'single_user'
            # Մեկ օգտանունի համար հարցնում ենք username-ը
            username_input = input("👤 Մուտքագրեք օգտանունը (դատարկ = փորձել բոլորը CSV-ից): ").strip()
            if username_input:
                self.single_username = username_input
            else:
                self.test_mode = 'multi_user'  # Եթե դատարկ է, գնում ենք բոլորի փորձարկման
        else:
            self.test_mode = 'multi_user'
        
        # Սյունակների անուններ
        if self.test_mode == 'single_user':
            default_pass_col = saved_config.get('last_password_column', self.password_column)
            pass_input = input(f"📊 Գաղտնաբառի սյունակ [{default_pass_col}]: ").strip()
            self.password_column = pass_input if pass_input else default_pass_col
        else:
            default_user_col = saved_config.get('last_username_column', self.username_column)
            default_pass_col = saved_config.get('last_password_column', self.password_column)
            
            user_input = input(f"👤 Օգտանունի սյունակ [{default_user_col}]: ").strip()
            pass_input = input(f"🔑 Գաղտնաբառի սյունակ [{default_pass_col}]: ").strip()
            
            self.username_column = user_input if user_input else default_user_col
            self.password_column = pass_input if pass_input else default_pass_col
        
        # Դադար
        default_delay = saved_config.get('last_delay', self.delay)
        delay_input = input(f"⏱️  Դադար փորձերի միջև (վայրկյան) [{default_delay}]: ").strip()
        self.delay = float(delay_input) if delay_input else default_delay
        
        # Փորձերի սահմանափակում
        max_input = input("🔢 Փորձերի առավելագույն քանակը (դատարկ = բոլորը): ").strip()
        self.max_attempts = int(max_input) if max_input else None
        
        self.save_config()
        return True
    
    def read_credentials_from_csv(self):
        """Կարդում է credentials-ները CSV ֆայլից"""
        credentials = []
        
        try:
            with open(self.csv_file, 'r', encoding='utf-8') as file:
                file.seek(0, 2)
                file_size = file.tell()
                file.seek(0)
                
                sample = file.read(1024)
                file.seek(0)
                
                try:
                    sniffer = csv.Sniffer()
                    delimiter = sniffer.sniff(sample).delimiter
                except:
                    delimiter = ','
                
                csv_reader = csv.DictReader(file, delimiter=delimiter)
                
                if not csv_reader.fieldnames:
                    print("❌ CSV ֆայլը դատարկ է")
                    return []
                
                print(f"\n📊 CSV ՖԱՅԼԻ ՏԵՂԵԿՈՒԹՅՈՒՆՆԵՐ:")
                print(f"   Ֆայլ: {self.csv_file}")
                print(f"   Չափ: {file_size/1024:.1f} KB")
                print(f"   Սյունակներ: {', '.join(csv_reader.fieldnames)}")
                print(f"   Եղանակ: {'Բոլոր user/pass զույգերը' if self.test_mode == 'multi_user' else 'Մեկ օգտանուն'}")
                
                if self.test_mode == 'multi_user':
                    # Ստուգում է username և password սյունակները
                    missing_cols = []
                    if self.username_column not in csv_reader.fieldnames:
                        missing_cols.append(self.username_column)
                    if self.password_column not in csv_reader.fieldnames:
                        missing_cols.append(self.password_column)
                    
                    if missing_cols:
                        print(f"\n⚠️  Հետևյալ սյունակները չեն գտնվել: {missing_cols}")
                        print("   Հնարավոր սյունակներ:")
                        for col in csv_reader.fieldnames:
                            print(f"   - {col}")
                        
                        if self.username_column not in csv_reader.fieldnames:
                            new_user_col = input("Մուտքագրեք username սյունակի անունը: ").strip()
                            if new_user_col in csv_reader.fieldnames:
                                self.username_column = new_user_col
                            else:
                                print("❌ Սյունակը չի գտնվել, փորձում եմ առաջինը")
                                self.username_column = csv_reader.fieldnames[0]
                        
                        if self.password_column not in csv_reader.fieldnames:
                            new_pass_col = input("Մուտքագրեք password սյունակի անունը: ").strip()
                            if new_pass_col in csv_reader.fieldnames:
                                self.password_column = new_pass_col
                            else:
                                print("❌ Սյունակը չի գտնվել, փորձում եմ երկրորդը")
                                self.password_column = csv_reader.fieldnames[1] if len(csv_reader.fieldnames) > 1 else csv_reader.fieldnames[0]
                
                file.seek(0)
                next(csv_reader)  # Բաց է թողնում վերնագիրը
                
                unique_combinations = set()
                
                for i, row in enumerate(csv_reader):
                    if self.test_mode == 'single_user':
                        # Մեկ օգտանուն - բոլոր գաղտնաբառերը
                        if hasattr(self, 'single_username'):
                            username = self.single_username
                        else:
                            # Եթե օգտանունը նշված չէ, ապա փորձում է բոլոր username-ները
                            if self.username_column in row and row[self.username_column]:
                                username = row[self.username_column].strip()
                            else:
                                continue
                        
                        if self.password_column in row and row[self.password_column]:
                            password = row[self.password_column].strip()
                            if username and password:
                                combo = f"{username}:{password}"
                                if combo not in unique_combinations:
                                    credentials.append({'username': username, 'password': password})
                                    unique_combinations.add(combo)
                    
                    else:  # multi_user
                        if self.username_column in row and self.password_column in row:
                            username = row[self.username_column].strip()
                            password = row[self.password_column].strip()
                            
                            if username and password:
                                combo = f"{username}:{password}"
                                if combo not in unique_combinations:
                                    credentials.append({'username': username, 'password': password})
                                    unique_combinations.add(combo)
                    
                    # Սահմանափակում
                    if self.max_attempts and len(credentials) >= self.max_attempts:
                        break
                
                print(f"\n✅ ԿԱՐԴԱՑՎԵԼ Է {len(credentials)} ՈՒՆԻԿԱԼ ՀԱՄԱԼԻՐ")
                
                if credentials:
                    print("\n📋 ԱՌԱՋԻՆ 5 ՀԱՄԱԼԻՐՆԵՐԸ:")
                    for i, cred in enumerate(credentials[:5], 1):
                        print(f"   {i}. {cred['username']}:{cred['password']}")
                    
                    if len(credentials) > 5:
                        print(f"   ... և {len(credentials)-5} այլ")
                
                return credentials
                
        except Exception as e:
            print(f"❌ Սխալ CSV կարդալու ժամանակ: {str(e)}")
            return []
    
    def test_credentials(self, username, password):
        """Փորձարկում է մեկ համալիրը"""
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        try:
            client.connect(
                self.host,
                port=self.port,
                username=username,
                password=password,
                timeout=self.timeout,
                banner_timeout=10,
                allow_agent=False,
                look_for_keys=False
            )
            
            client.close()
            return {
                'username': username, 
                'password': password, 
                'success': True, 
                'error': None
            }
            
        except paramiko.AuthenticationException:
            return {
                'username': username, 
                'password': password, 
                'success': False, 
                'error': 'Auth failed'
            }
        except socket.timeout:
            return {
                'username': username, 
                'password': password, 
                'success': False, 
                'error': 'Timeout'
            }
        except socket.error as e:
            return {
                'username': username, 
                'password': password, 
                'success': False, 
                'error': f'Socket: {str(e)}'
            }
        except Exception as e:
            return {
                'username': username, 
                'password': password, 
                'success': False, 
                'error': f'Error: {str(e)}'
            }
    
    def run_test(self):
        """Գործարկում է փորձարկումը"""
        credentials = self.read_credentials_from_csv()
        
        if not credentials:
            print("❌ Չկան համալիրներ փորձարկելու համար")
            return None
        
        print(f"\n🎯 ՍԿՍՎՈՒՄ Է SSH ՓՈՐՁԱՐԿՈՒՄԸ...")
        print(f"   Հոսթ: {self.host}:{self.port}")
        print(f"   Փորձարկման եղանակ: {'User/Pass զույգեր' if self.test_mode == 'multi_user' else 'Մեկ օգտանուն'}")
        print(f"   Համալիրների քանակ: {len(credentials)}")
        print(f"   Դադար: {self.delay} վայրկյան")
        print("-" * 60)
        
        self.start_time = time.time()
        
        # Փորձարկում է յուրաքանչյուր համալիրը
        for i, cred in enumerate(credentials, 1):
            username = cred['username']
            password = cred['password']
            
            # Առաջընթացի տող
            percent = (i / len(credentials)) * 100
            elapsed = time.time() - self.start_time
            
            if i > 1:
                eta = (elapsed / i) * (len(credentials) - i)
            else:
                eta = 0
            
            progress_bar = "█" * int(percent/2) + "░" * (50 - int(percent/2))
            
            status_text = f"{username}:{password[:10]}{'...' if len(password) > 10 else ''}"
            if len(status_text) > 30:
                status_text = status_text[:27] + "..."
            
            sys.stdout.write(f"\r[{progress_bar}] {i}/{len(credentials)} ({percent:.1f}%) | {status_text}")
            sys.stdout.flush()
            
            # Փորձարկում
            result = self.test_credentials(username, password)
            self.results.append(result)
            self.attempts += 1
            
            if result['success']:
                self.found_credentials = {'username': username, 'password': password}
                print(f"\n\n🎉 ✅ ՀԱՄԱԼԻՐԸ ԳՏՆՎԵԼ Է!")
                print(f"   👤 Օգտանուն: '{username}'")
                print(f"   🔑 Գաղտնաբառ: '{password}'")
                break
            
            if i < len(credentials):
                time.sleep(self.delay)
        
        self.show_summary()
        self.save_results()
        
        return self.found_credentials
    
    def show_summary(self):
        """Ցուցադրում է ամփոփումը"""
        elapsed_time = time.time() - self.start_time
        
        print("\n" + "="*60)
        print("ԱՐԴՅՈՒՆՔՆԵՐԻ ԱՄՓՈՓՈՒՄ")
        print("="*60)
        
        if self.found_credentials:
            print(f"✅ ՀԱՋՈՂՈՒԹՅՈՒՆ!")
            print(f"   🔓 Օգտանուն: {self.found_credentials['username']}")
            print(f"   🔑 Գաղտնաբառ: {self.found_credentials['password']}")
            print(f"   🌐 Հոսթ: {self.host}:{self.port}")
        else:
            print("❌ ՉԵՆ ԳՏՆՎԵԼ ՎԱՎԵՐ ՀԱՄԱԼԻՐՆԵՐ")
        
        print(f"\n📊 ՎԻՃԱԿԱԳՐՈՒԹՅՈՒՆ:")
        print(f"   ⏱️  Տևողություն: {elapsed_time:.2f} վայրկյան")
        print(f"   🔢 Փորձեր: {self.attempts}")
        if elapsed_time > 0:
            print(f"   🚀 Արագություն: {self.attempts/elapsed_time:.2f} փորձ/վայրկյան")
        print(f"   📅 Ամսաթիվ: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    def save_results(self):
        """Պահպանում է արդյունքները"""
        import json
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"ssh_results_{self.host}_{timestamp}.json"
        
        results_data = {
            'host': self.host,
            'port': self.port,
            'test_mode': self.test_mode,
            'total_attempts': self.attempts,
            'found_credentials': self.found_credentials,
            'csv_file': self.csv_file,
            'username_column': self.username_column,
            'password_column': self.password_column,
            'delay': self.delay,
            'start_time': datetime.fromtimestamp(self.start_time).strftime('%Y-%m-%d %H:%M:%S'),
            'end_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'duration_seconds': time.time() - self.start_time,
            'results': self.results[:100]
        }
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(results_data, f, indent=2, ensure_ascii=False)
            print(f"\n💾 Արդյունքները պահպանված են '{filename}' ֆայլում")
        except Exception as e:
            print(f"\n⚠️  Սխալ արդյունքները պահպանելու ժամանակ: {str(e)}")
    
    def create_example_csv(self):
        """Ստեղծում է օրինակ CSV ֆայլ"""
        import csv
        
        example_data = [
            {'id': 1, 'username': 'admin', 'password': 'admin123'},
            {'id': 2, 'username': 'admin', 'password': 'password'},
            {'id': 3, 'username': 'root', 'password': 'toor'},
            {'id': 4, 'username': 'root', 'password': 'root123'},
            {'id': 5, 'username': 'ubuntu', 'password': 'ubuntu'},
            {'id': 6, 'username': 'pi', 'password': 'raspberry'},
            {'id': 7, 'username': 'test', 'password': 'test123'},
            {'id': 8, 'username': 'user', 'password': 'user123'},
            {'id': 9, 'username': 'oracle', 'password': 'oracle'},
            {'id': 10, 'username': 'postgres', 'password': 'postgres'},
        ]
        
        default_filename = "ssh_credentials.csv"
        filename = input(f"📝 Ֆայլի անունը [{default_filename}]: ").strip() or default_filename
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['id', 'username', 'password'])
                writer.writeheader()
                writer.writerows(example_data)
            
            print(f"\n✅ Օրինակ CSV ֆայլը ստեղծված է: '{filename}'")
            self.csv_file = filename
            return True
            
        except Exception as e:
            print(f"❌ Սխալ ֆայլը ստեղծելու ժամանակ: {str(e)}")
            return False
    
    def run(self):
        """Հիմնական գործարկման ֆունկցիա"""
        print("="*60)
        print("SSH Credentials Փորձարկիչ")
        print("="*60)
        print("⚠️  ՕԳՏԱԳՈՐԾԵՔ ՄԻԱՅՆ ԹՈՒՅԼԱՏՐՎԱԾ ԹԵՍՏԵՐԻ ՀԱՄԱՐ!")
        print("="*60)
        
        self.get_inputs()
        
        print(f"\n{'='*60}")
        print("ԿՈՆՖԻԳՈՒՐԱՑԻԱ")
        print(f"{'='*60}")
        print(f"🎯 Հոսթ: {self.host}")
        print(f"🔌 Պորտ: {self.port}")
        print(f"📁 CSV ֆայլ: {self.csv_file}")
        print(f"🔧 Եղանակ: {'User/Pass զույգեր' if self.test_mode == 'multi_user' else 'Մեկ օգտանուն'}")
        if self.test_mode == 'multi_user':
            print(f"👤 Username սյունակ: {self.username_column}")
        print(f"🔑 Password սյունակ: {self.password_column}")
        print(f"⏱️  Դադար: {self.delay} վայրկյան")
        print(f"{'='*60}")
        
        confirm = input("\nՍկսե՞լ փորձարկումը (yes/no) [yes]: ").lower().strip()
        
        if confirm in ['', 'yes', 'y', 'այո', 'ա']:
            print("\n🔍 Ստուգում եմ կապը հոսթի հետ...")
            
            # Պարզ connection test
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(3)
                result = sock.connect_ex((self.host, self.port))
                sock.close()
                
                if result == 0:
                    print("✅ Հոսթը հասանելի է, սկսում եմ փորձարկումը...")
                    return self.run_test()
                else:
                    print("❌ Հնարավոր չէ կապ հաստատել հոսթի հետ")
                    retry = input("Շարունակե՞լ այնուամենայնիվ (yes/no): ").lower()
                    if retry in ['yes', 'y', 'այո', 'ա']:
                        return self.run_test()
                    else:
                        print("🔴 Փորձարկումը դադարեցված է")
                        return None
                        
            except Exception as e:
                print(f"❌ Connection սխալ: {str(e)}")
                retry = input("Շարունակե՞լ այնուամենայնիվ (yes/no): ").lower()
                if retry in ['yes', 'y', 'այո', 'ա']:
                    return self.run_test()
                else:
                    print("🔴 Փորձարկումը դադարեցված է")
                    return None
        else:
            print("🔴 Փորձարկումը չեղարկված է")
            return None


def main():
    """Հիմնական գործարկման կետ"""
    try:
        while True:
            tester = InteractiveSSHTester()
            result = tester.run()
            
            if result:
                print("\n✅ Փորձարկումը ավարտված է հաջողությամբ!")
            else:
                print("\n❌ Փորձարկումը ավարտված է առանց արդյունքի")
            
            again = input("\nՆոր փորձարկու՞մ (yes/no) [no]: ").lower().strip()
            if again not in ['yes', 'y', 'այո', 'ա']:
                print("\n👋 Ցտեսություն!")
                break
                
    except KeyboardInterrupt:
        print("\n\n🔴 Ծրագիրը դադարեցված է (Ctrl+C)")
    except Exception as e:
        print(f"\n❌ Անսպասելի սխալ: {str(e)}")


if __name__ == "__main__":
    try:
        import paramiko
        import csv
    except ImportError as e:
        print("❌ Բացակայում է պահանջվող գրադարանը")
        print(f"   Սխալ: {e}")
        print("\n📦 Տեղադրեք գրադարանները:")
        print("   pip install paramiko")
        sys.exit(1)
    
    main()