import streamlit as st
import time
from question_generator import QuestionGenerator
import threading
import queue
import json
from datetime import datetime
import os

# Page configuration
st.set_page_config(
    page_title="AI Excel Interview",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main {
        padding-top: 2rem;
    }
    .stChatMessage {
        background-color: #000000;
        color: #ffffff;
        border-radius: 10px;
        padding: 10px;
        margin: 10px 0;
    }
    .interviewer-message {
        background-color: #000000;
        color: #ffffff;
        border-left: 4px solid #1f77b4;
        padding: 15px;
        margin: 10px 0;
        border-radius: 5px;
    }
    .candidate-message {
        background-color: #000000;
        color: #ffffff;
        border-left: 4px solid #10b981;
        padding: 15px;
        margin: 10px 0;
        border-radius: 5px;
    }
    .feedback-section {
        background-color: #000000;
        color: #ffffff;
        border: 2px solid #f59e0b;
        border-radius: 10px;
        padding: 20px;
        margin: 20px 0;
    }
    .score-card {
        background-color: #000000;
        color: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 15px;
        margin: 10px 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

class StreamlitInterviewer:
    def __init__(self):
        if 'generator' not in st.session_state:
            try:
                st.session_state.generator = QuestionGenerator()
            except ValueError as e:
                st.error(f"Configuration Error: {str(e)}")
                st.error("Please check your .env file and ensure GEMINI_API_KEY is set correctly.")
                st.stop()
        
        if 'interview_started' not in st.session_state:
            st.session_state.interview_started = False
        
        if 'interview_complete' not in st.session_state:
            st.session_state.interview_complete = False
        
        if 'chat_history' not in st.session_state:
            st.session_state.chat_history = []
        
        if 'current_chat' not in st.session_state:
            st.session_state.current_chat = None
        
        if 'waiting_for_response' not in st.session_state:
            st.session_state.waiting_for_response = False
        
        if 'feedback_report' not in st.session_state:
            st.session_state.feedback_report = None

    def start_interview(self):
        """Initialize the interview session"""
        try:
            # Reset generator state
            st.session_state.generator = QuestionGenerator()
            st.session_state.generator.interview_history = []
            st.session_state.generator.evaluations = []
            st.session_state.generator.candidate_skill_level = "Unknown"
            st.session_state.generator.evaluation_scores = {
                "technical_accuracy": 0,
                "problem_solving": 0,
                "communication": 0,
                "excel_knowledge_breadth": 0,
                "excel_knowledge_depth": 0
            }
            
            # Start chat session
            st.session_state.current_chat = st.session_state.generator.model.start_chat(history=[])
            
            # System prompt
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
            - Ask only ONE specific question at a time about specific Excel concept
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
            
            # Get initial introduction
            first_prompt = "Begin the Excel technical interview with your introduction as Ninja. Ask the candidate to introduce themselves. Remember to be friendly and professional."
            response = st.session_state.current_chat.send_message(f"{system_prompt}\n\n{first_prompt}")
            
            # Add to chat history
            interviewer_message = response.text
            st.session_state.chat_history.append({"role": "interviewer", "content": interviewer_message})
            st.session_state.generator.interview_history.append(("Ninja", interviewer_message))
            
            st.session_state.interview_started = True
            st.session_state.waiting_for_response = True
            
            # Force a rerun to display the initial message
            st.rerun()
            
        except Exception as e:
            st.error(f"Error starting interview: {str(e)}")

    def send_candidate_response(self, response):
        """Send candidate response and get interviewer reply"""
        try:
            if not response.strip():
                st.warning("Please provide a response before submitting.")
                return
            
            # Add candidate response to history
            st.session_state.chat_history.append({"role": "candidate", "content": response})
            st.session_state.generator.interview_history.append(("Candidate", response))
            
            # Evaluate answer if this isn't the introduction
            if len(st.session_state.generator.interview_history) > 3:
                # Find the last question
                last_question = ""
                for i in range(len(st.session_state.generator.interview_history) - 1, -1, -1):
                    if st.session_state.generator.interview_history[i][0] == "Ninja" and "?" in st.session_state.generator.interview_history[i][1]:
                        last_question = st.session_state.generator.interview_history[i][1]
                        break
                
                if last_question:
                    evaluation = st.session_state.generator.evaluate_answer(last_question, response)
                    st.session_state.generator.evaluations.append(evaluation)
            
            # Get interviewer response
            interviewer_response = st.session_state.current_chat.send_message(response)
            interviewer_message = interviewer_response.text
            
            # Add to history
            st.session_state.chat_history.append({"role": "interviewer", "content": interviewer_message})
            st.session_state.generator.interview_history.append(("Ninja", interviewer_message))
            
            # Check if interview is complete
            completion_phrases = [
                "thank you for your time", "hr team will be in touch", 
                "conclude our interview", "interview is complete",
                "that completes our interview", "interview has concluded"
            ]
            
            if any(phrase in interviewer_message.lower() for phrase in completion_phrases):
                st.session_state.interview_complete = True
                st.session_state.waiting_for_response = False
                
                # Generate feedback report
                feedback_report = st.session_state.generator.generate_feedback_report()
                st.session_state.feedback_report = feedback_report
                st.session_state.generator.interview_history.append(("Feedback Report", feedback_report))
                
                # Save transcript
                st.session_state.generator.save_interview_transcript()
            else:
                st.session_state.waiting_for_response = True
            
        except Exception as e:
            st.error(f"Error processing response: {str(e)}")

    def display_chat_history(self):
        """Display the conversation history"""
        if not st.session_state.chat_history:
            st.info("🤖 Starting interview conversation...")
            return
            
        for message in st.session_state.chat_history:
            if message["role"] == "interviewer":
                st.markdown(f"""
                <div class="interviewer-message">
                    <strong>🤖 Ninja (Interviewer):</strong><br>
                    {message["content"]}
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div class="candidate-message">
                    <strong>👤 You (Candidate):</strong><br>
                    {message["content"]}
                </div>
                """, unsafe_allow_html=True)

    def display_feedback_report(self):
        """Display the final feedback report"""
        if st.session_state.feedback_report:
            # Parse the feedback report
            lines = st.session_state.feedback_report.split('\n')
            
            # Header
            st.markdown("""
            <div style="text-align: center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; border-radius: 15px; margin: 20px 0;">
                <h1 style="color: white; margin: 0; font-size: 2.5em;">📊 PERFORMANCE EVALUATION REPORT</h1>
                <p style="color: white; opacity: 0.9; margin: 10px 0 0 0; font-size: 1.2em;">Excel Technical Interview Assessment</p>
            </div>
            """, unsafe_allow_html=True)
            
            # Parse report content
            skill_level = ""
            overall_score = ""
            scores = {}
            strengths = []
            weaknesses = []
            recommendations = []
            
            current_section = ""
            for line in lines:
                line = line.strip()
                if "Overall Skill Level Assessment:" in line:
                    skill_level = line.split(":")[1].strip()
                elif "Overall Score:" in line:
                    overall_score = line.split(":")[1].strip()
                elif line.startswith("- Technical Accuracy:"):
                    scores["Technical Accuracy"] = line.split(":")[1].strip()
                elif line.startswith("- Problem Solving:"):
                    scores["Problem Solving"] = line.split(":")[1].strip()
                elif line.startswith("- Communication:"):
                    scores["Communication"] = line.split(":")[1].strip()
                elif line.startswith("- Excel Knowledge Breadth:"):
                    scores["Excel Knowledge Breadth"] = line.split(":")[1].strip()
                elif line.startswith("- Excel Knowledge Depth:"):
                    scores["Excel Knowledge Depth"] = line.split(":")[1].strip()
                elif line == "STRENGTHS:":
                    current_section = "strengths"
                elif line == "AREAS FOR IMPROVEMENT:":
                    current_section = "weaknesses"
                elif line == "RECOMMENDATIONS:":
                    current_section = "recommendations"
                elif line.startswith("- ") and current_section == "strengths":
                    strengths.append(line[2:])
                elif line.startswith("- ") and current_section == "weaknesses":
                    weaknesses.append(line[2:])
                elif line.startswith("- ") and current_section == "recommendations":
                    recommendations.append(line[2:])
            
            # Main content in columns
            col1, col2 = st.columns([2, 1])
            
            with col1:
                # Skill Level & Overall Score
                st.markdown("### 🎯 Assessment Summary")
                
                # Skill level with color coding
                if skill_level == "Advanced":
                    st.success(f"**Skill Level:** {skill_level} 🏆")
                elif skill_level == "Intermediate":
                    st.info(f"**Skill Level:** {skill_level} 📈")
                else:
                    st.warning(f"**Skill Level:** {skill_level} 📚")
                
                # Overall score with large display
                score_num = overall_score.split('/')[0] if '/' in overall_score else overall_score
                st.metric("Overall Score", overall_score, help="Weighted average across all assessment criteria")
                
                # Score Breakdown
                st.markdown("### 📊 Detailed Score Breakdown")
                
                # Create score visualization
                score_cols = st.columns(2)
                score_items = list(scores.items())
                
                for i, (category, score) in enumerate(score_items):
                    with score_cols[i % 2]:
                        score_value = float(score.split('/')[0]) if '/' in score else float(score)
                        progress = score_value / 10.0
                        
                        # Color based on score
                        if score_value >= 8.0:
                            color = "#28a745"  # Green
                        elif score_value >= 6.0:
                            color = "#ffc107"  # Yellow
                        else:
                            color = "#dc3545"  # Red
                        
                        st.markdown(f"""
                        <div style="background-color: #1e1e1e; padding: 15px; border-radius: 10px; margin: 5px 0; border-left: 4px solid {color};">
                            <div style="color: white; font-weight: bold; margin-bottom: 5px;">{category}</div>
                            <div style="color: {color}; font-size: 1.2em; font-weight: bold;">{score}</div>
                            <div style="background-color: #333; height: 8px; border-radius: 4px; margin-top: 8px;">
                                <div style="background-color: {color}; height: 8px; width: {progress*100}%; border-radius: 4px;"></div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                
                # Strengths
                if strengths:
                    st.markdown("### 💪 Key Strengths")
                    for strength in strengths:
                        st.markdown(f"✅ {strength}")
                
                # Areas for Improvement
                if weaknesses:
                    st.markdown("### 🎯 Areas for Improvement")
                    for weakness in weaknesses:
                        st.markdown(f"🔄 {weakness}")
                
                # Recommendations
                if recommendations:
                    st.markdown("### 📚 Personalized Recommendations")
                    for rec in recommendations:
                        st.markdown(f"📖 {rec}")
            
            with col2:
                # Side panel with summary and actions
                st.markdown("""
                <div style="background-color: #1e1e1e; padding: 20px; border-radius: 15px; color: white; margin-top: 20px;">
                    <h3 style="color: #4CAF50; margin-top: 0;">🏆 Interview Complete!</h3>
                    <p>Your Excel skills have been thoroughly evaluated across multiple dimensions.</p>
                    <hr style="border-color: #333;">
                    <p><strong>Assessment Duration:</strong> Interactive Session</p>
                    <p><strong>Questions Evaluated:</strong> Multiple</p>
                    <p><strong>Evaluation Method:</strong> AI-Powered Analysis</p>
                </div>
                """, unsafe_allow_html=True)
                
                # Action buttons
                st.markdown("### 📋 Actions")
                
                # Download transcript button
                if os.path.exists("excel_interview_transcript.txt"):
                    with open("excel_interview_transcript.txt", "r") as f:
                        transcript_content = f.read()
                    
                    st.download_button(
                        label="📄 Download Full Transcript",
                        data=transcript_content,
                        file_name=f"excel_interview_transcript_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain",
                        use_container_width=True
                    )
                
                # Share results (placeholder)
                st.button("📤 Share Results", use_container_width=True, help="Feature coming soon!")
                
                # Performance insights
                st.markdown("""
                <div style="background-color: #0d1117; padding: 15px; border-radius: 10px; border: 1px solid #30363d; margin-top: 20px;">
                    <h4 style="color: #58a6ff; margin-top: 0;">💡 Quick Insights</h4>
                    <p style="color: #c9d1d9; font-size: 0.9em;">This assessment evaluates practical Excel knowledge essential for data analysis, financial modeling, and business operations.</p>
                </div>
                """, unsafe_allow_html=True)

def main():
    st.title("🎯 AI-Powered Excel Skills Interview")
    st.markdown("### Take your technical Excel assessment with our AI interviewer **Ninja**")
    
    interviewer = StreamlitInterviewer()
    
    # Sidebar with instructions
    with st.sidebar:
        st.header("📋 Interview Instructions")
        st.markdown("""
        **How it works:**
        1. Click "Start Interview" to begin
        2. Answer questions naturally and thoroughly
        3. Be specific about Excel functions and features
        4. Ask for clarification if needed
        5. Complete the interview to get your performance report
        
        **Tips for Success:**
        - Mention specific Excel functions (VLOOKUP, PivotTables, etc.)
        - Explain your thought process
        - Give concrete examples when possible
        - Be honest about your experience level
        """)
        
        if st.session_state.interview_started and not st.session_state.interview_complete:
            st.info("💬 Interview in progress...")
            st.metric("Messages Exchanged", len(st.session_state.chat_history))
        
        if st.session_state.interview_complete:
            st.success("✅ Interview Complete!")
    
    # Main interface
    if not st.session_state.interview_started:
        st.markdown("""
        <div style="text-align: center; padding: 40px; background-color: #f8f9fa; border-radius: 10px; margin: 20px 0;">
            <h2>Welcome to Your Excel Skills Assessment</h2>
            <p style="font-size: 18px; color: #666;">
                Our AI interviewer <strong>Ninja</strong> will assess your Excel proficiency through an interactive conversation.
                The interview typically takes 10-15 minutes and covers various Excel topics based on your experience level.
            </p>
            <p style="font-size: 16px; color: #888;">
                Click the button below when you're ready to begin!
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("🚀 Start Excel Interview", type="primary", use_container_width=True):
                with st.spinner("Initializing your interview with Ninja..."):
                    interviewer.start_interview()
                st.rerun()
    
    elif st.session_state.interview_complete:
        # Show final results
        interviewer.display_chat_history()
        
        st.markdown("---")
        interviewer.display_feedback_report()
        
        # Option to start new interview
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("🔄 Take Another Interview", type="secondary", use_container_width=True):
                # Reset session state
                for key in ['interview_started', 'interview_complete', 'chat_history', 
                           'current_chat', 'waiting_for_response', 'feedback_report']:
                    if key in st.session_state:
                        del st.session_state[key]
                st.rerun()
    
    else:
        # Interview in progress
        st.markdown("### 💬 Interview Conversation")
        
        # Display chat history
        interviewer.display_chat_history()
        
        # Input area
        if st.session_state.waiting_for_response:
            st.markdown("---")
            with st.form("response_form", clear_on_submit=True):
                st.markdown("**Your Response:**")
                candidate_response = st.text_area(
                    "Type your answer here...",
                    height=100,
                    placeholder="Provide a detailed response about your Excel experience and knowledge..."
                )
                
                col1, col2 = st.columns([3, 1])
                with col2:
                    submit_button = st.form_submit_button("📤 Send Response", type="primary", use_container_width=True)
                
                if submit_button and candidate_response:
                    with st.spinner("Ninja is thinking..."):
                        interviewer.send_candidate_response(candidate_response)
                    st.rerun()
        else:
            st.info("⏳ Waiting for Ninja's response...")

if __name__ == "__main__":
    main()

