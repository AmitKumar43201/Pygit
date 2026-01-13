import argparse
import sys

from utils.Repository import Repository

def main():
    parser = argparse.ArgumentParser(description='PyGit - A simple git clone')
    subparsers = parser.add_subparsers(dest='command', help='Available commands')

    # 'init' command
    init_parser = subparsers.add_parser('init', help='Initialize a new repository')

    # 'add' command
    add_parser = subparsers.add_parser('add', help='Add files to the staging area')
    add_parser.add_argument('filePaths', nargs='+',  help='path of files you want to add in staging area')
    
    # 'commit'
    commit_parser = subparsers.add_parser('commit',help="Creates a new commit")
    commit_parser.add_argument('-m','--message',help="commit message",required=True)
    
    args = parser.parse_args()

    if not args.command:
        print("No command provided")
        parser.print_help()
        return

    try:
        print(args)
        repo = Repository()
        print('root dir: ',repo.path)
        if args.command == "init":
            if not repo.init():
                print("Already Initialized")
        elif args.command == "add":
            if not repo.git_dir.exists():
                print("not a repo")
                return  
            for file_path in args.filePaths:
                print('file path: ',file_path)
                repo.add(file_path)
            return
        elif args.command == "commit":
            if not repo.git_dir.exists():
                print("not a repo")
                return 
            repo.commit(args.message)
            
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
