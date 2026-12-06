from ..contracts import AIError,PROVIDER_ERROR
class AgentProvider:
    name="agent"
    def generate_json(self,request):
        raise AIError(PROVIDER_ERROR,"Agent mode uses request and proposal files, not an API call")
class NoneProvider(AgentProvider):
    name="none"
