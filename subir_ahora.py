import subprocess

repo_url = "https://" + "github.com/balderasantosyasociados-collab/BASA_ITBIS_System_DGII.git"

subprocess.run(["git", "remote", "remove", "origin"], capture_output=True)
subprocess.run(["git", "remote", "add", "origin", repo_url], check=True)
subprocess.run(["git", "branch", "-M", "main"], check=True)
subprocess.run(["git", "add", "."], check=True)
subprocess.run(["git", "commit", "-m", "BASA V15 Full Produccion 100/100"], capture_output=True)

res = subprocess.run(["git", "push", "-u", "origin", "main", "--force"], capture_output=True, text=True)
print(res.stdout)
print(res.stderr)
