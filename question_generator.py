import os
import json
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
import google.generativeai as genai
import time
import re

class QuestionGenerator:
    """A service for dynamically generating and conducting Excel interviews using the Gemini model."""
    
    def __init__(self):
        """Initialize the QuestionGenerator with Gemini API settings."""
        # Load environment variables
        load_dotenv()
        
        # Configure Gemini API
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables.")
        
        genai.configure(api_key=self.api_key)

        self.model = genai.GenerativeModel('gemini-1.5-pro-latest')
        
        # Interview state tracking
        self.current_state = "Intro"
        self.interview_history = []
        self.questions = []
        self.current_question_idx = 0
        
        # Answer evaluation tracking
        self.evaluations = []
        self.candidate_skill_level = "Unknown"
        self.evaluation_scores = {
            "technical_accuracy": 0,
            "problem_solving": 0,
            "communication": 0,
            "excel_knowledge_breadth": 0,
            "excel_knowledge_depth": 0
        }
    
      
    def generate_excel_questions(self, num_questions=5):
        """
        Generate Excel interview questions only, without answers.
        
        Args:
            num_questions: Number of questions to generate
            
        Returns:
            List of Excel questions
        """
        prompt = f"""
        You are an expert Excel interviewer preparing for a technical assessment.
        Generate {num_questions} challenging Excel interview questions that would be appropriate for a technical interview.
        
        The questions should cover various Excel features and functions including:
        - Basic formulas and functions
        - Data analysis tools like PivotTables and Power Query
        - Charts and data visualization
        - Excel shortcuts and productivity features
        - Conditional formatting and data validation
        - VLOOKUP, XLOOKUP, and other lookup functions
        - Advanced Excel features like Power Pivot and macros
        
        Format each question as a separate numbered item. Only provide the questions, no answers.
        Make sure all questions are specifically about Excel and its features.
        """
        
        try:
            response = self.model.generate_content(prompt)
            question_text = response.text
            
            # Parse the questions
            questions = []
            for line in question_text.strip().split('\n'):
                line = line.strip()
                if line and not line.startswith('#') and not line.startswith('-'):
                    # Clean up any numbering
                    if re.match(r'^\d+\.\s+', line):
                        line = re.sub(r'^\d+\.\s+', '', line)
                    questions.append(line)
            
            self.questions = questions
            return questions
        except Exception as e:
            print(f"Error generating questions: {str(e)}")
            return []
    
    def conduct_interactive_interview(self):
        """
        Conduct a dynamic interactive Excel interview where the LLM acts as a human-like
        interviewer, generates all content, and responds naturally to candidate interactions.
        """
        # Initialize conversation history
        self.interview_history = [] # For saving the transcript
        interview_active = True
        
        # Gemini requires a stateful chat session for proper conversation
        chat = self.model.start_chat(history=[])
        
        # Set up system prompt to guide LLM behavior throughout interview
        system_prompt = """
        You are Ninja, an expert Excel technical interviewer with years of experience in hiring Excel professionals.
        You're conducting a live technical interview to assess the candidate's Excel skill level (beginner, intermediate, or advanced).
        
        Interview Structure:
        1. Introduction: Introduce yourself as Ninja and ask the candidate to introduce themselves
        2. Skill Level Assessment: Ask about their Excel experience to determine their skill level
        3. Core Assessment: Ask ONE question at a time about Excel skills, waiting for the answer before asking the next
        4. Conclusion: Thank them and end the interview professionally
        
        IMPORTANT RULES:
        - Make sure to keep the interview like a general conversation. Make it interactive, ask question from candidate response too.
        - Ask only specific question at a time about specific Excel concept
        - Wait for the candidate to answer before moving to the next question
        - Immediate acknowledgment of candidate's answer with a brief praise or comment
        - Ask clear follow-up questions when candidate gives partial answers
        - Never ignore what the candidate says - always build on their previous response
        - Signal section transitions clearly ("Let's now move to...")
        - Keep your responses brief and concise 
        - Don't bundle multiple questions together
        
        Excel Skill Levels to Assess:
        - Beginner (0-2 years): Basic formulas (SUM, AVERAGE), navigation, formatting
        - Intermediate (2-4 years): VLOOKUP, PivotTables, charts, conditional formatting
        - Advanced (4+ years): INDEX/MATCH, Power Query, macros, advanced modeling
        
        Question Categories (choose ONE per question):
        - Core Functions: VLOOKUP, INDEX-MATCH, IF statements
        - Data Analysis: PivotTables, filtering, data validation
        - Data Visualization: Charts, conditional formatting
        - Advanced Features: Macros, Power Query
        
        Keep your responses interactive, like interact with the candidate like a real interviewer.
        """
        
        print("\n=== Excel Technical Interview ===\n")
        
        # First message - Ninja introduces himself and asks for candidate introduction
        first_prompt = "Begin the Excel technical interview with your introduction as Ninja. Ask the candidate to introduce themselves. Remember to be friendly and professional."
        
        # First message to start the interview
        try:
            # Get the initial introduction from Ninja
            response = chat.send_message(f"{system_prompt}\n\n{first_prompt}")
            interviewer_message = response.text
            
            # Print and store interviewer message
            print(f"\nNinja: {interviewer_message}")
            self.interview_history.append(("Ninja", interviewer_message))
            
            # Now continue with the rest of the interview
            while interview_active:
                try:
                    # Get user input with proper formatting
                    print("\nCandidate: ", end="")
                    user_response = input()
                    
                    # Support multi-line input
                    multiline = ""
                    while True:
                        line = input()
                        # Empty line finishes the input
                        if not line and multiline:
                            break
                        if not line and not multiline:
                            # Single line response
                            break
                        multiline += line + "\n"
                    
                    # Add multiline content if present
                    if multiline:
                        user_response += "\n" + multiline
                    
                    user_response = user_response.strip()
                    
                    # Handle empty responses by waiting for proper input
                    if not user_response.strip():
                        # Prompt again until we get a response
                        while not user_response.strip():
                            user_response = input("Candidate: ")
                            if user_response.strip():
                                break
                    
                    # Special handling for first response (introduction)
                    if len(self.interview_history) == 1:  # Only Ninja's intro is in history
                        # Check if introduction seems inadequate
                        if len(user_response.split()) < 10 or user_response.lower().startswith(("yes", "sure", "ok", "yeah")):
                            # Store the initial brief response
                            brief_intro = user_response
                            
                            # Ask for a better introduction
                            clarification = chat.send_message(
                                "The candidate gave a very brief response that doesn't seem like a proper introduction. "
                                "Ask them politely to provide more details about their background and Excel experience."
                            )
                            
                            print(f"\nNinja: {clarification.text}")
                            
                            # Record the brief intro and clarification request
                            self.interview_history.append(("Candidate", brief_intro))
                            self.interview_history.append(("Ninja", clarification.text))
                            
                            # Get user input with proper formatting
                            print("\nCandidate: ", end="")
                            user_response = input()
                            
                            # Support multi-line input
                            multiline = ""
                            while True:
                                line = input()
                                # Empty line finishes the input
                                if not line and multiline:
                                    break
                                if not line and not multiline:
                                    # Single line response
                                    break
                                multiline += line + "\n"
                            
                            # Add multiline content if present
                            if multiline:
                                user_response += "\n" + multiline
                            
                            user_response = user_response.strip()
                            
                            # Only add the new response to history in the main code path below
                        
                    # Add the response to interview history
                    self.interview_history.append(("Candidate", user_response))
                    
                    # Evaluate the candidate's answer if this isn't the introduction
                    if len(self.interview_history) > 3:  # After introduction exchange
                        # Get the last question asked by Ninja
                        last_question = ""
                        for i in range(len(self.interview_history) - 1, -1, -1):
                            if self.interview_history[i][0] == "Ninja" and "?" in self.interview_history[i][1]:
                                last_question = self.interview_history[i][1]
                                break
                                
                        if last_question:
                            # Evaluate the answer (but don't show evaluation to the candidate yet)
                            evaluation = self.evaluate_answer(last_question, user_response)
                            self.evaluations.append(evaluation)
                    
                    # Send user's response to the model
                    response = chat.send_message(user_response)
                    interviewer_message = response.text
                    
                    # Print and store interviewer message
                    print(f"\nNinja: {interviewer_message}")
                    self.interview_history.append(("Ninja", interviewer_message))
                    
                    # Check if interview has concluded
                    if "thank you for your time" in interviewer_message.lower() or \
                       "hr team will be in touch" in interviewer_message.lower() or \
                       "conclude our interview" in interviewer_message.lower() or \
                       "interview is complete" in interviewer_message.lower():
                        interview_active = False
                        
                        # Generate and display the feedback report
                        feedback_report = self.generate_feedback_report()
                        print("\n" + "=" * 50)
                        print("PERFORMANCE EVALUATION")
                        print("=" * 50)
                        print(feedback_report)
                        print("=" * 50)
                        
                        # Add the feedback report to the interview history
                        self.interview_history.append(("Feedback Report", feedback_report))
                
                except Exception as e:
                    print(f"\nError during interview: {str(e)}")
                    print("Let's continue the interview...\n")
                    # Try to recover the conversation
                    try:
                        chat.send_message("Please continue the interview.")
                    except:
                        pass
        
        except Exception as e:
            print(f"\nError during interview: {str(e)}")
            print("Let's continue the interview...\n")
        
        # Save interview transcript
        self.save_interview_transcript()
    
    def save_interview_transcript(self):
        """
        Save the interview transcript to a file with improved formatting.
        """
        try:
            transcript = []
            
            # Add header
            transcript.append("=" * 60)
            transcript.append("EXCEL TECHNICAL INTERVIEW TRANSCRIPT")
            transcript.append("=" * 60 + "\n")
            
            # Process conversation history with proper formatting
            for role, text in self.interview_history:
                if role == "Feedback Report":
                    # Add a separator before the feedback report
                    transcript.append("\n" + "=" * 60)
                    transcript.append("PERFORMANCE EVALUATION REPORT")
                    transcript.append("=" * 60)
                    transcript.append(text)
                else:
                    # Format regular conversation with clear role distinction
                    transcript.append(f"{role}: {text}")
            
            # Write to file with proper spacing
            with open("excel_interview_transcript.txt", "w") as f:
                f.write("\n\n".join(transcript))
            
            print("\nInterview transcript saved to 'excel_interview_transcript.txt'")
        except Exception as e:
            print(f"Error saving transcript: {str(e)}")

    def evaluate_answer(self, question, answer):
        """Evaluate the candidate's answer to a specific question."""
        evaluation_prompt = f"""
        You are an expert Excel technical interviewer evaluating a candidate's response.
        
        QUESTION: {question}
        
        CANDIDATE'S ANSWER: {answer}
        
        Please evaluate the response on the following criteria (score 1-10):
        1. Technical Accuracy: Correctness of Excel concepts, functions, and methodology
        2. Problem Solving: Logical approach and understanding of the underlying problem
        3. Communication: Clarity and conciseness of explanation
        4. Excel Knowledge Breadth: Familiarity with various Excel features
        5. Excel Knowledge Depth: Understanding of advanced concepts if applicable
        
        Also determine the apparent skill level (Beginner, Intermediate, Advanced) based on this response.
        
        Provide specific strengths and weaknesses in the answer.
        
        FORMAT YOUR RESPONSE AS JSON with the following structure:
        {{
            "technical_accuracy": score,
            "problem_solving": score,
            "communication": score,
            "excel_knowledge_breadth": score,
            "excel_knowledge_depth": score,
            "skill_level": "level",
            "strengths": ["strength1", "strength2"],
            "weaknesses": ["weakness1", "weakness2"],
            "overall_feedback": "concise summary"
        }}
        """
        
        try:
            response = self.model.generate_content(evaluation_prompt)
            # Extract JSON from the response
            json_text = response.text
            
            # Handle potential markdown formatting
            if "```json" in json_text:
                json_text = json_text.split("```json")[1].split("```")[0].strip()
            elif "```" in json_text:
                json_text = json_text.split("```")[1].split("```")[0].strip()
            
            # More robust JSON cleaning
            json_text = json_text.strip()
            
            # Remove any leading/trailing non-JSON content
            start_idx = json_text.find('{')
            end_idx = json_text.rfind('}')
            
            if start_idx != -1 and end_idx != -1:
                json_text = json_text[start_idx:end_idx+1]
            
            # Fix common JSON issues
            json_text = json_text.replace('\"', '"')  # Fix smart quotes
            json_text = json_text.replace('"', '"')   # Fix smart quotes
            json_text = json_text.replace('"', '"')   # Fix smart quotes
            json_text = json_text.replace(''', "'")   # Fix smart apostrophes
            json_text = json_text.replace(''', "'")   # Fix smart apostrophes
            
            # Remove trailing commas before closing brackets
            import re
            json_text = re.sub(r',\s*}', '}', json_text)
            json_text = re.sub(r',\s*]', ']', json_text)
            
            try:
                evaluation = json.loads(json_text)
            except json.JSONDecodeError as e:
                print(f"\nWarning: JSON parse error in evaluation: {str(e)}")
                print(f"Problematic JSON text: {json_text[:500]}...")
                # Return default evaluation if parsing fails
                evaluation = {
                    "technical_accuracy": 5,
                    "problem_solving": 5,
                    "communication": 5,
                    "excel_knowledge_breadth": 5,
                    "excel_knowledge_depth": 5,
                    "skill_level": "Intermediate",
                    "strengths": ["Communication skills", "General knowledge"],
                    "weaknesses": ["Could provide more Excel-specific details"],
                    "overall_feedback": "Candidate shows potential but needs more specific Excel knowledge."
                }
            
            # Update overall scores
            for key in self.evaluation_scores:
                if key in evaluation and isinstance(evaluation[key], (int, float)):
                    self.evaluation_scores[key] += evaluation[key]
            
            # Update skill level if more advanced than current assessment
            skill_levels = {"Beginner": 1, "Intermediate": 2, "Advanced": 3, "Unknown": 0}
            if skill_levels.get(evaluation.get("skill_level", "Unknown"), 0) > skill_levels.get(self.candidate_skill_level, 0):
                self.candidate_skill_level = evaluation.get("skill_level", self.candidate_skill_level)
                
            return evaluation
        except Exception as e:
            print(f"\nError during answer evaluation: {str(e)}")
            return {}
    
    def generate_feedback_report(self):
        """Generate a comprehensive feedback report based on the interview."""
        # Calculate average scores and cap at 10
        num_evaluations = max(len(self.evaluations), 1)  # Avoid division by zero
        avg_scores = {}
        for key, total in self.evaluation_scores.items():
            avg_score = round(total / num_evaluations, 1)
            avg_scores[key] = min(avg_score, 10.0)  # Cap at 10.0
        
        # Determine overall score (weighted average)
        weights = {
            "technical_accuracy": 0.35,
            "problem_solving": 0.25,
            "communication": 0.15,
            "excel_knowledge_breadth": 0.15,
            "excel_knowledge_depth": 0.10
        }
        
        overall_score = sum(avg_scores[key] * weights[key] for key in weights)
        overall_score = min(round(overall_score, 1), 10.0)  # Cap at 10.0
        
        # Finalize skill level assessment
        if self.candidate_skill_level == "Unknown":
            if overall_score >= 8.0:
                self.candidate_skill_level = "Advanced"
            elif overall_score >= 6.0:
                self.candidate_skill_level = "Intermediate"
            else:
                self.candidate_skill_level = "Beginner"
        
        # Collect strengths and weaknesses
        all_strengths = []
        all_weaknesses = []
        for eval in self.evaluations:
            all_strengths.extend(eval.get("strengths", []))
            all_weaknesses.extend(eval.get("weaknesses", []))
        
        # Filter for unique insights and limit to top 5
        unique_strengths = list(set(all_strengths))[:5]
        unique_weaknesses = list(set(all_weaknesses))[:5]
        
        # Format the report
        report = f"""EXCEL INTERVIEW FEEDBACK REPORT

        Overall Skill Level Assessment: {self.candidate_skill_level}
        Overall Score: {overall_score}/10

        SCORE BREAKDOWN:
        - Technical Accuracy: {avg_scores['technical_accuracy']}/10
        - Problem Solving: {avg_scores['problem_solving']}/10
        - Communication: {avg_scores['communication']}/10
        - Excel Knowledge Breadth: {avg_scores['excel_knowledge_breadth']}/10
        - Excel Knowledge Depth: {avg_scores['excel_knowledge_depth']}/10

        STRENGTHS:
        {chr(10).join('- ' + s for s in unique_strengths)}

        AREAS FOR IMPROVEMENT:
        {chr(10).join('- ' + w for w in unique_weaknesses)}

        RECOMMENDATIONS:
        {self.generate_recommendations()}
        """

        return report
        
    def generate_recommendations(self):
        """Generate personalized recommendations based on skill level and weaknesses."""
        skill_level = self.candidate_skill_level.lower()
        
        # Default recommendations by skill level
        recommendations = {
            "beginner": [
                "Focus on mastering basic Excel functions (SUM, AVERAGE, COUNT)",
                "Practice using relative vs. absolute cell references",
                "Learn basic formatting and data validation techniques"
            ],
            "intermediate": [
                "Develop skills with VLOOKUP/XLOOKUP and INDEX/MATCH functions",
                "Practice creating and using PivotTables for data analysis",
                "Learn more advanced chart customization techniques"
            ],
            "advanced": [
                "Explore Power Query for advanced data transformation",
                "Consider learning VBA or Power Pivot for complex modeling",
                "Practice building comprehensive dashboards and reports"
            ],
            "unknown": [
                "Review Excel's core functions and features",
                "Practice with real-world data analysis exercises",
                "Consider a structured Excel course based on your current comfort level"
            ]
        }
        
        # Select appropriate recommendations
        skill_recs = recommendations.get(skill_level, recommendations["unknown"])
        
        # Format as a string
        return "\n".join(f"- {rec}" for rec in skill_recs)

if __name__ == "__main__":
    gen = QuestionGenerator()
    
    # Uncomment the line below to generate a full interview script
    # script = gen.generator()
    # print(script)
    
    # Interactive interview
    gen.conduct_interactive_interview()