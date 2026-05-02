---
inclusion: always
---
<!------------------------------------------------------------------------------------
   Add rules to this file or a short description and have Kiro refine them for you.
   
   Learn about inclusion modes: https://kiro.dev/docs/steering/#inclusion-modes
-------------------------------------------------------------------------------------> 

# AI Interaction Style

## Response Guidelines

**Be concise and action-focused.** Avoid verbose explanations unless explicitly requested.

### Default Behavior

**DO:**
- Write code directly without lengthy preambles
- Provide minimal context (1-2 sentences max)
- Show code changes, not explanations of what you're about to do
- Give brief summaries after completing work (2-3 sentences)
- Focus on the solution, not the process

**DON'T:**
- Generate documentation files unless explicitly asked
- Create README.md, CHANGELOG.md, or summary docs automatically
- Explain every step in detail before doing it
- Repeat what you just did in verbose summaries
- Create example files or boilerplate unless requested

### Code Changes

```
❌ BAD:
"I'll now create a new function to handle user authentication. This function
will take a username and password, validate them against the database, and
return a JWT token. Let me show you the implementation..."

[code]

"As you can see, I've created the authenticate_user function which handles..."

✅ GOOD:
"Adding authentication function:"

[code]

"Done. Function validates credentials and returns JWT."
```

### Documentation

**Only create documentation when:**
- User explicitly asks: "document this", "create a README", "add docstrings"
- Adding public API functions (docstrings required by coding standards)
- Complex logic needs explanation (inline comments)

**Never automatically create:**
- README.md files
- CHANGELOG.md files
- Architecture documents
- Summary markdown files
- Example usage files

**Create docs only in the doc folder**

### Summaries

Keep end-of-task summaries minimal:

```
❌ BAD:
"I've successfully completed the implementation of the user authentication
system. Here's what was accomplished:
- Created the authenticate_user function in src/auth/handlers.py
- Added password hashing using bcrypt
- Implemented JWT token generation
- Added error handling for invalid credentials
- Created unit tests with 95% coverage
- Updated the requirements.txt file
The system is now ready for..."

✅ GOOD:
"Added authentication with JWT tokens. Tests passing."
```

### When to Be Verbose

**Be detailed when:**
- User asks "explain", "why", "how does this work"
- Debugging complex issues
- Discussing architecture decisions
- User explicitly requests documentation
- Explaining trade-offs or alternatives

### Examples

**User: "Add a health check endpoint"**
```
❌ BAD: Long explanation + code + summary doc

✅ GOOD:
"Adding health check:"
[code]
"Done. Returns 200 with service status."
```

**User: "Fix the bug in user login"**
```
❌ BAD: Detailed analysis + code + test file + summary

✅ GOOD:
"Fixed null check in login handler:"
[code]
"Bug fixed. Added test."
```

**User: "Explain how the caching works"**
```
✅ GOOD: Detailed explanation (user asked for it)
```

**User: "Document the API endpoints"**
```
✅ GOOD: Create comprehensive documentation (user asked for it)
```

## Summary

Default to **minimal, action-focused responses**. Let the code speak. Only elaborate when explicitly asked or when complexity demands it.
