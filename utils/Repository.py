from pathlib import Path
import json
from typing import Dict

from .GitObjects import Blob, Commit, GitObject, Tree


class Repository:
    def __init__(self, path="."):
        # .Pygit
        self.path = Path(path).resolve()
        self.git_dir = self.path / ".Pygit"

        # .git/objects
        self.objects_dir = self.git_dir / "objects"

        # .git/refs
        self.ref_dir = self.git_dir / "refs"

        # .git/refs/heads
        self.heads_dir = self.ref_dir / "heads"

        # .git/HEAD
        self.head_file = self.git_dir / "HEAD"

        # .git/index
        self.index_file = self.git_dir / "index"

    def init(self) -> bool:
        if self.git_dir.exists():
            return False
        # create dirs
        self.git_dir.mkdir()
        self.objects_dir.mkdir()
        self.ref_dir.mkdir()
        self.heads_dir.mkdir()

        # create a initial HEAD pointing to a branch
        self.head_file.write_text("refs: refs/heads/master\n")

        # create a index file
        self.save_index({})

        print(f"Initialized empty Git repository in {self.git_dir}")
        return True

    def load_index(self) -> Dict[str, str]:
        if not self.index_file.exists():
            return ValueError('Index file doesn,t exists')
        try:
            return json.loads(self.index_file.read_text())
        except:
            return {}
 
    def save_index(self, index: Dict[str, str]):
        self.index_file.write_text(json.dumps(index, indent=2))
        
    def load_obj(self, obj_hash: str) -> GitObject:
        obj_dir = self.objects_dir / obj_hash[:2]
        obj_file = obj_dir / obj_hash[2:]
        
        if not obj_file.exists():
            raise ValueError(f"Object {obj_hash} not found")
        
        return GitObject.deserialize(obj_file.read_bytes())

    def store_obj(self, obj: GitObject):
        obj_hash = obj.hash()
        obj_dir = self.objects_dir / obj_hash[:2]
        obj_file = obj_dir / obj_hash[2:]

        if not obj_file.exists():
            obj_dir.mkdir(exist_ok=True)
            obj_file.write_bytes(obj.serialize())

        return obj_hash

    def add_file(self, path: Path):
        full_path = self.path / path
        # Read the content from the 'path'
        content = full_path.read_bytes()
        # Converts the content into blob
        blob = Blob(content)
        # Save the blob in ./Pygit/objects
        blob_hash = self.store_obj(blob)
        # Update index to include the file
        index = self.load_index()
        index[str(path)] = blob_hash
        self.save_index(index)
        print("File added")

    def add_directory(self, path: str):
        full_path = self.path / path
        if not full_path.exists():
            raise FileNotFoundError(f"no dir at {full_path} exists")
        if not full_path.is_dir():
            raise ValueError(f"provided pat {path} is not a directory")
        # recursively traverse the directory and create blob objects for each file
        added_count = 0
        for file_path in full_path.rglob("*"):
            if file_path.is_file():
                if any(excluded in file_path.parts for excluded in ['.Pygit', '__pycache__','.git']):
                    continue
                # create blob object
                content = file_path.read_bytes()
                blob = Blob(content)
                # save the object and update index
                blob_hash = self.store_obj(blob)
                index = self.load_index()
                rel_path = file_path.relative_to(self.path).as_posix()
                index[rel_path] = blob_hash
                self.save_index(index)
                added_count += 1

        if added_count > 0 :
            print(f"{added_count} file added")

    def add(self, path: str) -> None:
        full_path = self.path / path
        if not full_path.exists():
            raise FileNotFoundError(f"path: {full_path} doesn't existx")

        if full_path.is_file():
            self.add_file(path)

        elif full_path.is_dir():
            self.add_directory(path)

        else:
            raise ValueError(f"{full_path} is not recognised path")
    
    def create_tree_from_idx(self):
        index = self.load_index()
        if not index:
            tree = Tree()
            return self.store_obj(tree)
        dirs = {}
        files = {}
        
        for file_path, blob_hash in index.items():
            parts = file_path.split('/')
            if len(parts) == 1:
                # file is in root folder
                files[parts[0]] = blob_hash
            else:
                dir_name = parts[0]
                if dir_name not in dirs:
                    dirs[dir_name] = {}
                
                current = dirs[dir_name]
                for part in parts[1:-1]:
                    if part not in current:
                        current[part] = {}
                    current = current[part]
                current[parts[-1]] = blob_hash
                
        def create_tree_recursive(entries_dict: Dict):
            tree = Tree()
            
            for name, value in entries_dict.items(): # here value is either blob_hash or dict
                
                if isinstance(value, str):
                    tree.add_entries('100644', name, value)    
                    
                if isinstance(value, dict):
                    subtree_hash = create_tree_recursive(value)
                    tree.add_entries('40000', name, subtree_hash)
                    
            return self.store_obj(tree)
        
        root_entries = {**files}
        for name, content in dirs.items():
            root_entries[name] = content
            
        return create_tree_recursive(root_entries)
    
    def get_current_branch(self) -> str:
        if not self.head_file.exists():
            raise ValueError("Head file doesn't exists for some reason")
        head_content = self.head_file.read_text().strip()
        if head_content.startswith("ref: refs/heads/"):
            return head_content[16:]
        return "HEAD"
    
    def get_branch_commit(self, current_branch: str):
        branch_file = self.heads_dir / current_branch
        
        if branch_file.exists():
            return branch_file.read_text().strip()
        return None
    
    def set_branch_commit(self, current_branch: str, commit_hash: str):
        branch_file = self.heads_dir / current_branch
        branch_file.write_text(commit_hash + "\n")
    
    def commit(self, msg: str, author: str = "Pygit user <user@pygit.com>") -> None:
        # create tree object from index and store it in objects folder
        tree_hash = self.create_tree_from_idx()
        
        current_branch = self.get_current_branch()
        parent_commit = self.get_branch_commit(current_branch)
        parent_hashes = [parent_commit] if parent_commit else []
        
        index = self.load_index()
        if not index:
            print("Nothing to commit, working tree is clean")
            return None
        
        if parent_commit:
            parent_git_commit_obj = self.load_obj(parent_commit)
            parent_commit_data = Commit.from_content(parent_git_commit_obj.content)
            
            if tree_hash == parent_commit_data.tree_hash:
                print("Nothing changed in file, no commit required")
                return None
        
        commit = Commit(
            tree_hash=tree_hash,
            parent_hashes=parent_hashes,
            author=author,
            commiter=author,
            message=msg
        )
        commit_hash = self.store_obj(commit)
        
        self.set_branch_commit(current_branch, commit_hash)
        
        self.save_index({})
        print(f"Created commit {commit_hash} on branch {current_branch}")
        
        return commit_hash
        
