# ==============================================================================
# BREATHCUTS SHORTCUT PRACTICE PLAYGROUND
==============================================================================
# Use this file to master the default shortcuts with our extension!
#
# QUICK CHEAT SHEET:
# ------------------------------------------------------------------------------
# Action                  | Breath Type
# ------------------------------------------------------------------------------
# Top of Page             | Long Inhale
# Bottom of Page          | Long Exhale
# Toggle Line Comment     | Two Short Exhales
# Fold (Collapse) Code    | Short Inhale
# Save File               | Short Exhale
# ==============================================================================


# 🎯 PRACTICE 1: LINE COMMENTING - Two Short Exhales
# Place your cursor on the three lines below and blow two short breaths
# Then try toggling them back and forth!

# print("If you can see this in the terminal without errors...")
# print("...you successfully mastered...")
# print("...the line commenting shortcut!")


# 🎯 PRACTICE 2: FUNCTION FOLDING (COLLAPSING) - Short Inhale
# Put your cursor anywhere inside the functions below. 
# Perform a short inhale to fold it out of sight.
# Repeat to bring it back!

# def calculate_factorial(n):
    """A long function just here to help you practice folding code."""
    # if n < 0:
        return "Factorial is not defined for negative numbers"
    elif n == 0 or n == 1:
        return 1
    else:
        result = 1
        for i in range(2, n + 1):
            result *= i
        return result


# def analyze_text_data(text):
    """Another meaty function perfect for testing your folding shortcuts."""
    cleaned_text = text.strip().lower()
    words = cleaned_text.split()
    word_count = len(words)
    unique_words = set(words)
    
    metrics = {
        "total_words": word_count,
        "unique_words": len(unique_words),
        "character_count": len(cleaned_text)
    }
    return metrics


# 🎯 PRACTICE 3: SAVE FILE - Short Exhale
# Lets try saving all of our hard work!
# Perform a short exhale to save the current file!


# 🎯 PRACTICE 4: TOP & BOTTOM OF PAGE NAVIGATION - Long Inhale/Exhale
# Ready to jump up and down this file?
# Perform a long inhale to jump up several lines until you get to the top. 

# Once you are up there, use some long exhales to teleport right back 
# down here!


# ==============================================================================
# 🎉 YOU MADE IT TO THE BOTTOM!
# ==============================================================================
# 
# Keep practicing until these shortcuts feel like muscle memory.
# 
# Additionally, you can choose to change what shortcut each breath 
# performs in the extension settings
# Click the gear icon > settings > extensions > Breathcuts Settings
# or alternatively ctrl+shift+P and activate "Breathcuts: Configure Breathcuts"
