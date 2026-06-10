"""
AWS Bedrock Client for Claude Opus 4.6
Handles LLM calls for profile analysis, validation, and match generation
"""

import logging
import json
import boto3
from typing import Optional, List, Dict, Any, Union
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class BedrockClient:
    """
    Client for AWS Bedrock Claude Opus 4.6
    """

    def __init__(
        self,
        region: str = "us-east-1",
        model_id: str = "us.anthropic.claude-opus-4-6-v1",
        max_tokens: int = 4096,
        temperature: float = 0.3
    ):
        """
        Initialize Bedrock client

        Args:
            region: AWS region
            model_id: Claude model ID
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0-1)
        """
        self.region = region
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.temperature = temperature

        # Initialize Bedrock client
        try:
            self.client = boto3.client(
                service_name="bedrock-runtime",
                region_name=region
            )
            logger.info(f"Initialized Bedrock client for {model_id}")
        except Exception as e:
            logger.error(f"Failed to initialize Bedrock client: {e}")
            raise

    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ) -> Optional[str]:
        """
        Invoke Claude model with prompt

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            max_tokens: Override max tokens
            temperature: Override temperature

        Returns:
            Model response text or None on error
        """
        try:
            # Build messages
            messages = [
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            # Build request body
            body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens or self.max_tokens,
                "temperature": temperature or self.temperature,
                "messages": messages
            }

            # Add system prompt if provided
            if system_prompt:
                body["system"] = system_prompt

            # Invoke model
            response = self.client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(body)
            )

            # Parse response
            response_body = json.loads(response['body'].read())

            # Extract text from content
            if response_body.get("content"):
                text = response_body["content"][0].get("text", "")
                logger.debug(f"Model response length: {len(text)} chars")
                return text

            logger.error("No content in response")
            return None

        except ClientError as e:
            logger.error(f"Bedrock API error: {e}")
            return None

        except Exception as e:
            logger.error(f"Failed to invoke model: {e}")
            return None

    # ==========================================
    # SPECIALIZED METHODS FOR OUR USE CASE
    # ==========================================

    def extract_research_queries(self, student_profile: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Extract search queries from student profile

        Args:
            student_profile: Student profile dictionary

        Returns:
            List of query dictionaries with research_area and keywords
        """
        system_prompt = """You are an expert at analyzing student profiles and generating targeted research queries for PhD supervisor matching."""

        prompt = f"""Analyze this student profile and generate 3-5 targeted search queries for finding PhD supervisors.

Student Profile:
{json.dumps(student_profile, indent=2)}

For each query, provide:
1. research_area: A clear research area name
2. keywords: A list of 5-10 specific keywords/terms
3. semantic_query: A natural language query string

Output as JSON array:
[
  {{
    "research_area": "...",
    "keywords": ["...", "..."],
    "semantic_query": "..."
  }}
]

Focus on the student's specific interests, skills, and prior work. Be specific and technical."""

        response = self.invoke(prompt, system_prompt=system_prompt)

        if response:
            try:
                # Extract JSON from response
                start = response.find("[")
                end = response.rfind("]") + 1
                if start >= 0 and end > start:
                    queries = json.loads(response[start:end])
                    logger.info(f"Extracted {len(queries)} research queries")
                    return queries
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse queries: {e}")

        return []

    def verify_domain_fit(
        self,
        student_profile: Dict[str, Any],
        researcher: Dict[str, Any],
        papers: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Verify if researcher's domain fits student's interests

        Args:
            student_profile: Student profile
            researcher: Researcher profile
            papers: Researcher's papers

        Returns:
            Dictionary with 'matches' (bool) and 'reasoning' (str)
        """
        system_prompt = """You are an expert at matching PhD students with supervisors based on research fit. Be critical and identify domain mismatches."""

        # Prepare paper summaries
        paper_summaries = []
        for paper in papers[:5]:  # Top 5 papers
            paper_summaries.append({
                "title": paper.get("title"),
                "year": paper.get("year"),
                "venue": paper.get("venue")
            })

        prompt = f"""Determine if this researcher is a good domain fit for the student.

Student Research Interests:
{json.dumps(student_profile.get('research_interests', []), indent=2)}

Student Background:
{student_profile.get('intro_call_summary', 'N/A')}

Researcher Name: {researcher.get('name')}
Research Areas: {researcher.get('research_areas', [])}
Recent Papers: {json.dumps(paper_summaries, indent=2)}

Answer in JSON format:
{{
  "matches": true/false,
  "confidence": "high/medium/low",
  "reasoning": "Brief explanation of why this is or isn't a good match. If NOT a match, explain the domain mismatch specifically."
}}

Be strict: reject if the research domains don't actually align (e.g., military ammunition vs biomaterials, fire archaeology vs pilgrimage studies)."""

        response = self.invoke(prompt, system_prompt=system_prompt, max_tokens=500)

        if response:
            try:
                start = response.find("{")
                end = response.rfind("}") + 1
                if start >= 0 and end > start:
                    result = json.loads(response[start:end])
                    return result
            except json.JSONDecodeError:
                pass

        return {"matches": True, "confidence": "low", "reasoning": "Unable to verify"}

    def check_career_stage(
        self,
        researcher: Dict[str, Any],
        papers: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Check if researcher is at appropriate career stage (not PhD student)

        Args:
            researcher: Researcher profile
            papers: Researcher's papers

        Returns:
            Dictionary with 'is_supervisor' (bool) and 'reasoning' (str)
        """
        system_prompt = """You are an expert at determining academic career stages from publication records."""

        prompt = f"""Determine if this person can supervise PhD students (not a PhD student themselves).

Name: {researcher.get('name')}
Institution: {researcher.get('institution')}
H-Index: {researcher.get('h_index')}
Paper Count: {researcher.get('paper_count')}
Last Publication: {researcher.get('last_publication_year')}
Research Areas: {researcher.get('research_areas', [])}

Recent Papers (positions):
"""
        for paper in papers[:5]:
            prompt += f"- {paper.get('year')}: {paper.get('title')} [Position: {paper.get('author_position')}]\n"

        prompt += """
Answer in JSON:
{
  "is_supervisor": true/false,
  "career_stage": "PhD student / Postdoc / Assistant Prof / Associate Prof / Full Prof / Researcher",
  "reasoning": "Brief explanation based on publication patterns and metrics"
}

Red flags for PhD students:
- Very low h-index (<3)
- Few papers (<5)
- Mostly second/middle author
- Very recent publication start"""

        response = self.invoke(prompt, system_prompt=system_prompt, max_tokens=500)

        if response:
            try:
                start = response.find("{")
                end = response.rfind("}") + 1
                if start >= 0 and end > start:
                    result = json.loads(response[start:end])
                    return result
            except json.JSONDecodeError:
                pass

        # Conservative default: assume they can supervise
        return {
            "is_supervisor": True,
            "career_stage": "Unknown",
            "reasoning": "Unable to verify"
        }

    def generate_why_match(
        self,
        student_profile: Dict[str, Any],
        researcher: Dict[str, Any],
        papers: List[Dict[str, Any]]
    ) -> str:
        """
        Generate personalized match explanation

        Args:
            student_profile: Student profile
            researcher: Researcher profile
            papers: Researcher's top papers

        Returns:
            2-3 sentence personalized explanation
        """
        system_prompt = """You are an expert at explaining research fit between PhD students and supervisors. Be specific and reference actual work."""

        # Prepare context
        student_background = {
            "interests": student_profile.get("research_interests", []),
            "background": student_profile.get("intro_call_summary", ""),
            "skills": student_profile.get("skills", [])
        }

        top_papers = [
            {
                "title": p.get("title"),
                "year": p.get("year"),
                "citations": p.get("citations")
            }
            for p in papers[:3]
        ]

        prompt = f"""Write a 2-3 sentence personalized explanation of why this researcher is a good match for the student.

Student Profile:
{json.dumps(student_background, indent=2)}

Researcher: {researcher.get('name')} at {researcher.get('institution')}
Research Areas: {researcher.get('research_areas', [])}
Top Recent Papers:
{json.dumps(top_papers, indent=2)}

Requirements:
- Reference specific papers or work
- Connect to student's background/interests
- Keep it concise (2-3 sentences max)
- Make it actionable (student can reference this in email)

Example format:
"Dr. [Name]'s recent work on [specific topic] ([year]) directly aligns with your interest in [student interest]. Their paper on [title] addresses [specific challenge] that relates to your [student background]. Their expertise in [area] would provide strong mentorship for your proposed research on [topic]."

Write only the match explanation, no preamble:"""

        response = self.invoke(prompt, system_prompt=system_prompt, max_tokens=300)

        if response:
            # Clean up response
            explanation = response.strip()
            # Remove common prefixes
            for prefix in ["Here's the match explanation:", "Match explanation:", "Explanation:"]:
                if explanation.startswith(prefix):
                    explanation = explanation[len(prefix):].strip()
            return explanation

        return f"Research interests align with your work in {student_profile.get('research_interests', ['this area'])[0]}."

    def batch_generate_why_match(
        self,
        student_profile: Dict[str, Any],
        matches: List[tuple]  # (researcher, papers)
    ) -> List[str]:
        """
        Generate why_match for multiple researchers in one call

        Args:
            student_profile: Student profile
            matches: List of (researcher, papers) tuples

        Returns:
            List of match explanations
        """
        system_prompt = """You are an expert at explaining research fit. Generate concise, specific match explanations."""

        # Build batch prompt
        prompt = f"""Student Profile:
Research Interests: {student_profile.get('research_interests', [])}
Background: {student_profile.get('intro_call_summary', '')[:200]}

Generate a 2-sentence match explanation for each researcher below:

"""

        for i, (researcher, papers) in enumerate(matches[:10], 1):  # Max 10 per batch
            prompt += f"""\n{i}. {researcher.get('name')} at {researcher.get('institution')}
Research: {researcher.get('research_areas', [])[:3]}
Top Paper: {papers[0].get('title') if papers else 'N/A'} ({papers[0].get('year') if papers else 'N/A'})
---
"""

        prompt += """\nOutput format (JSON array):
[
  "Match explanation for researcher 1...",
  "Match explanation for researcher 2...",
  ...
]

Be specific and reference actual work. Keep each explanation to 2 sentences max."""

        response = self.invoke(prompt, system_prompt=system_prompt, max_tokens=2000)

        if response:
            try:
                start = response.find("[")
                end = response.rfind("]") + 1
                if start >= 0 and end > start:
                    explanations = json.loads(response[start:end])
                    return explanations
            except json.JSONDecodeError:
                pass

        # Fallback: generate simple explanations
        return [
            f"Research aligns with your interests in {student_profile.get('research_interests', ['this area'])[0]}."
            for _ in matches
        ]


if __name__ == "__main__":
    # Test Bedrock client (requires AWS credentials)
    print("Testing Bedrock Client...")
    print("Note: This requires valid AWS credentials with Bedrock access")

    try:
        client = BedrockClient()

        # Test simple invocation
        prompt = "Explain what a PhD supervisor does in one sentence."
        response = client.invoke(prompt)

        if response:
            print(f"\nTest prompt: {prompt}")
            print(f"Response: {response}")
            print("\nBedrock client test passed!")
        else:
            print("No response received (check AWS credentials)")

    except Exception as e:
        print(f"Test failed: {e}")
        print("Make sure AWS credentials are configured with Bedrock access")
