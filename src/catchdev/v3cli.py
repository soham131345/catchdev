"""v0.3 command groups. None of these commands alter deterministic evidence semantics."""
from __future__ import annotations
import difflib,json,os
from pathlib import Path
import click
from .ai.contracts import AIError
from .ai.service import generate,write_agent_package,accept_repair,repairable,discover,proof_label
from .ai.artifacts import write_artifact
from .ai.schemas import SCHEMAS
from .ai.validation import validate_response
from .ai.testproof import execute_test_proposal
from .evidence import read_evidence
from .output import explain_text
from .config import load_config
from .engine import Engine

def _external(flag):
    path=Path(".catchdev.toml")
    return flag or (path.is_file() and load_config(path).ai_allow_external)

def _ai_options(f):
    f=click.option("--provider",default="ollama",type=click.Choice(["agent","gemini","ollama","anthropic","openai","openai-compatible"]))(f)
    f=click.option("--model",default=None)(f); f=click.option("--base-url",default=None)(f)
    f=click.option("--allow-external",is_flag=True,help="Permit redacted prompts to leave this machine")(f); return f

def register(main):
    @main.command("replay-policy")
    @click.argument("evidence_file",type=click.Path(exists=True,dir_okay=False))
    @click.option("--offline",is_flag=True,default=True,help="Guaranteed: replay never runs evidence commands")
    @click.option("--policy",type=click.Path(exists=True,dir_okay=False),default=None)
    @click.option("--exception-store",type=click.Path(),default=None)
    def replay_policy_command(evidence_file,offline,policy,exception_store):
        """Replay deterministic policy offline. Alias: catch replay."""
        from .evidence import replay_policy
        decision=replay_policy(read_evidence(evidence_file),policy,exception_store); click.echo(json.dumps(decision,indent=2,sort_keys=True)); raise click.exceptions.Exit(decision["exit_code"])

    @main.command()
    @_ai_options
    @click.option("--max-attempts",default=3,type=click.IntRange(1,3))
    @click.option("--evidence",default="catch-evidence.json",type=click.Path(exists=True,dir_okay=False))
    @click.option("--repo",default=".",type=click.Path(file_okay=False))
    @click.option("--print-request",is_flag=True)
    @click.option("--accept-proposal",type=click.Path(exists=True,dir_okay=False),default=None)
    @click.option("--request-dir",default=".catchdev/agent-request")
    @click.option("--allow-test-edits",is_flag=True)
    @click.option("--approve",is_flag=True,help="Apply the validated proposal after printing its scope")
    @click.option("--base",default=None)
    def repair(provider,model,base_url,allow_external,max_attempts,evidence,repo,print_request,accept_proposal,request_dir,allow_test_edits,approve,base):
        """Preview: bounded advisory repair; only a fresh verification can succeed."""
        try:
            data=read_evidence(evidence); selected=repairable(data)
            if not selected: click.echo("No NEW or CHANGED observations require repair. Deterministic verdict unchanged."); return
            if provider=="agent" and (print_request or not accept_proposal):
                path=write_agent_package(request_dir,"repair",data,selected); click.echo(f"Agent request written to {path}"); click.echo("Return proposal JSON, then run catch repair --provider agent --accept-proposal proposal.json --approve"); return
            if accept_proposal:
                result=accept_repair(data,accept_proposal,repo,allow_test_edits,approve)
                click.echo(json.dumps(result,indent=2))
                if result["status"]!="APPLIED": return
            else:
                request,response,counts=generate("repair",data,provider,model,base_url,_external(allow_external),selected=selected)
                write_artifact(Path(".catchdev/ai")/"repair.json","catchdev.ai.repair-artifact.v0",data,request,response,counts)
                proposal=Path(".catchdev/ai/proposal.json"); proposal.parent.mkdir(parents=True,exist_ok=True); proposal.write_text(json.dumps(response.parsed_json,indent=2)+"\n")
                click.echo(json.dumps(response.parsed_json,indent=2))
                if not approve: click.echo("Review proposal.json and rerun with --approve"); return
                accept_repair(data,proposal,repo,allow_test_edits,True)
            config=load_config(Path(repo)/".catchdev.toml")
            for attempt in range(1,max_attempts+1):
                post=Engine(repo).verify(config,base); click.echo(f"Verification attempt {attempt}: {post.verdict} exit {post.exit_code}")
                from .evidence import write_evidence
                write_evidence(post,evidence)
                if post.exit_code==0: return
                if provider=="agent":
                    write_agent_package(request_dir,"repair",post.to_dict(),repairable(post.to_dict())); click.echo("Further repair requires a new proposal. Attempt budget preserved."); raise click.exceptions.Exit(post.exit_code)
            raise click.exceptions.Exit(1)
        except (AIError,OSError,ValueError) as exc: raise click.ClickException(str(exc)) from exc

    @main.command("test")
    @_ai_options
    @click.option("--for","observation",required=True)
    @click.option("--evidence",default="catch-evidence.json",type=click.Path(exists=True,dir_okay=False))
    @click.option("--proposal",type=click.Path(exists=True,dir_okay=False),default=None)
    @click.option("--approve",is_flag=True)
    @click.option("--repo",default=".")
    @click.option("--base",default="main")
    @click.option("--command",default="python -m pytest -q")
    def test_ai(provider,model,base_url,allow_external,observation,evidence,proposal,approve,repo,base,command):
        """Preview: propose and prove a regression test without weakening existing tests."""
        try:
            data=read_evidence(evidence)
            if not proposal:
                request,response,counts=generate("test",data,provider,model,base_url,_external(allow_external),selected=[observation])
                if observation not in response.parsed_json.get("observation_ids",[observation]): raise AIError("INVALID_RESPONSE","Selected observation mismatch")
                proposal_path=Path(".catchdev/ai/test-proposal.json"); proposal_path.parent.mkdir(parents=True,exist_ok=True); proposal_path.write_text(json.dumps(response.parsed_json,indent=2)+"\n"); write_artifact(".catchdev/ai/test.json","catchdev.ai.test-artifact.v0",data,request,response,counts); proposal=str(proposal_path); click.echo(response.parsed_json["unified_diff"])
            candidate=json.loads(Path(proposal).read_text()); validate_response("test",candidate,SCHEMAS["test"],data)
            if not approve: click.echo("Review only. Rerun with --approve to execute the candidate in isolated base/current snapshots."); return
            click.echo(json.dumps(execute_test_proposal(repo,base,candidate["unified_diff"],command),indent=2))
        except (AIError,OSError,ValueError) as exc: raise click.ClickException(str(exc)) from exc

    @main.command()
    @_ai_options
    @click.option("--advisory-only",is_flag=True,default=True)
    @click.option("--evidence",default="catch-evidence.json",type=click.Path(exists=True,dir_okay=False))
    def review(provider,model,base_url,allow_external,advisory_only,evidence):
        """Preview: namespaced AI_ADVISORY findings, never policy observations."""
        try:
            data=read_evidence(evidence); request,response,counts=generate("review",data,provider,model,base_url,_external(allow_external))
            result={"schema_version":"catchdev.ai.review-artifact.v0","severity":"AI_ADVISORY","run_id":data["run_id"],"evidence_digest":data["evidence_digest"],"findings":response.parsed_json["findings"]}
            write_artifact(".catchdev/ai/review-provenance.json","catchdev.ai.review-provenance.v0",data,request,response,counts)
            Path(".catchdev/ai").mkdir(parents=True,exist_ok=True); Path(".catchdev/ai/review.json").write_text(json.dumps(result,indent=2)+"\n"); click.echo(json.dumps(result,indent=2))
        except (AIError,OSError) as exc: raise click.ClickException(str(exc)) from exc

    policy=click.Group("policy",help="Validate and explain versioned policy bundles")
    @policy.command("validate")
    @click.argument("path",type=click.Path(exists=True,dir_okay=False))
    def policy_validate(path):
        from .team.policy import load_policy
        data=load_policy(path); click.echo("VALID "+data["policy_digest"])
    @policy.command("explain")
    @click.argument("path",type=click.Path(exists=True,dir_okay=False))
    def policy_explain(path):
        from .team.policy import load_policy,explain_policy
        click.echo(json.dumps(explain_policy(load_policy(path)),indent=2))
    main.add_command(policy)

    evidence_group=click.Group("evidence",help="Sign and authenticate exact evidence bytes")
    @evidence_group.command("sign")
    @click.argument("path",type=click.Path(exists=True,dir_okay=False))
    @click.option("--key-file",required=True,type=click.Path(exists=True,dir_okay=False))
    @click.option("--output",default=None)
    def evidence_sign(path,key_file,output):
        from .signing.ed25519 import sign
        out=sign(path,key_file,output or path+".sig.json"); click.echo(str(out))
    @evidence_group.command("verify")
    @click.argument("envelope",type=click.Path(exists=True,dir_okay=False))
    @click.option("--evidence",required=False,type=click.Path(),default=None)
    @click.option("--public-key",required=True,type=click.Path(exists=True,dir_okay=False))
    @click.option("--trusted-key",multiple=True)
    def evidence_verify(envelope,evidence,public_key,trusted_key):
        from .signing.ed25519 import verify
        try:
            evidence_path = evidence or envelope.removesuffix(".sig.json")
            click.echo(json.dumps(verify(evidence_path,envelope,public_key,list(trusted_key) or None),indent=2))
        except ValueError as exc: raise click.ClickException(str(exc)) from exc
    @evidence_group.command("generate-key")
    @click.option("--private-key",required=True)
    @click.option("--public-key",required=True)
    def evidence_key(private_key,public_key):
        from .signing.ed25519 import generate_key
        generate_key(private_key,public_key); click.echo("Ed25519 keypair generated. Keep the private key outside the repository.")
    @evidence_group.command("export-dsse")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False))
    @click.option("--output", required=True)
    @click.option("--signature", type=click.Path(exists=True, dir_okay=False), default=None)
    def evidence_dsse(path, output, signature):
        from .signing.dsse import export_dsse
        click.echo(str(export_dsse(path, output, signature)))
    main.add_command(evidence_group)

    history=click.Group("history",help="SQLite-backed finalized evidence history")
    store_option=click.option("--store",default=".catchdev/history/history.db")
    @history.command("list")
    @store_option
    @click.option("--repository",default=None)
    @click.option("--revision",default=None)
    @click.option("--check",default=None)
    @click.option("--outcome",default=None)
    @click.option("--since",default=None)
    def history_list(store,repository,revision,check,outcome,since):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).list_runs(repository,revision,check,outcome,since),indent=2))
    @history.command("show")
    @click.argument("run_id")
    @store_option
    def history_show(run_id,store):
        from .history.sqlite_store import SQLiteStore
        try: click.echo(json.dumps(SQLiteStore(store).show(run_id),indent=2))
        except KeyError: raise click.ClickException("Run not found")
    @history.command("add")
    @click.argument("evidence_file",type=click.Path(exists=True,dir_okay=False))
    @store_option
    def history_add(evidence_file,store):
        from .history.sqlite_store import SQLiteStore
        click.echo(SQLiteStore(store).add_run(read_evidence(evidence_file)))
    @history.command("compare")
    @click.argument("left")
    @click.argument("right")
    @store_option
    def history_compare(left,right,store):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).compare(left,right),indent=2))
    @history.command("recurrent")
    @store_option
    def history_recurrent(store):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).recurrent(),indent=2))
    @history.command("unknown")
    @store_option
    def history_unknown(store):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).unknown_causes(),indent=2))
    @history.command("retention")
    @click.option("--days",required=True,type=click.IntRange(1))
    @store_option
    def history_retention(days,store):
        from .history.sqlite_store import SQLiteStore
        from .team.retention import cutoff
        click.echo(f"Expired {SQLiteStore(store).retention(cutoff(days))} runs")
    main.add_command(history)

    exceptions=click.Group("exceptions",help="Bound exception approval and revocation")
    @exceptions.command("approve")
    @click.argument("exception_id",required=False)
    @click.option("--store",default=".catchdev/history/history.db")
    @click.option("--repository",required=True)
    @click.option("--check",required=True)
    @click.option("--reason",required=True)
    @click.option("--expires",required=True)
    @click.option("--requester",required=True)
    @click.option("--approver",required=True)
    @click.option("--fingerprint",default="*")
    @click.option("--scope",default="*")
    def exceptions_approve(exception_id,store,repository,check,reason,expires,requester,approver,fingerprint,scope):
        from .history.sqlite_store import SQLiteStore
        click.echo(SQLiteStore(store).approve_exception(repository,check,reason,expires,requester,approver,fingerprint,scope,exception_id=exception_id))
    @exceptions.command("revoke")
    @click.argument("exception_id")
    @click.option("--store",default=".catchdev/history/history.db")
    @click.option("--actor",required=True)
    @click.option("--reason",required=True)
    def exceptions_revoke(exception_id,store,actor,reason):
        from .history.sqlite_store import SQLiteStore
        SQLiteStore(store).revoke_exception(exception_id,actor,reason); click.echo("REVOKED")
    @exceptions.command("list")
    @click.option("--store",default=".catchdev/history/history.db")
    def exceptions_list(store):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).open_exceptions(),indent=2))
    @exceptions.command("audit")
    @click.argument("exception_id")
    @click.option("--store",default=".catchdev/history/history.db")
    def exceptions_audit(exception_id,store):
        from .history.sqlite_store import SQLiteStore
        click.echo(json.dumps(SQLiteStore(store).audit(exception_id),indent=2))
    main.add_command(exceptions)

    @main.command("gate")
    @click.argument("evidence_file",type=click.Path(exists=True,dir_okay=False))
    @click.option("--signature",type=click.Path(exists=True,dir_okay=False))
    @click.option("--public-key",type=click.Path(exists=True,dir_okay=False))
    @click.option("--trusted-key",multiple=True)
    @click.option("--subject-revision")
    @click.option("--required-check",multiple=True)
    @click.option("--policy-digest")
    def gate(evidence_file,signature,public_key,trusted_key,subject_revision,required_check,policy_digest):
        """Stable offline release gate over schema, digest, policy, coverage, and identity."""
        from .signing.gate import check_gate
        try: click.echo(json.dumps(check_gate(evidence_file,signature=signature,public_key=public_key,trusted_keys=list(trusted_key) or None,subject_revision=subject_revision,required_checks=list(required_check),policy_digest=policy_digest),indent=2))
        except ValueError as exc: raise click.ClickException(str(exc)) from exc

    team=click.Group("team",help="Optional self-hosted OIDC team API")
    @team.command("serve")
    @click.option("--host",default="127.0.0.1")
    @click.option("--port",default=8765)
    @click.option("--store",default=".catchdev/history/history.db")
    @click.option("--oidc-public-key",required=True,type=click.Path(exists=True,dir_okay=False))
    @click.option("--issuer",required=True)
    @click.option("--audience",required=True)
    def team_serve(host,port,store,oidc_public_key,issuer,audience):
        from .history.sqlite_store import SQLiteStore
        from .team.server import OIDCMiddleware,serve
        click.echo("Self-hosted team API. Local SQLite identities elsewhere remain audit labels only.")
        serve(host,port,SQLiteStore(store),OIDCMiddleware(oidc_public_key,issuer,audience))
    main.add_command(team)
