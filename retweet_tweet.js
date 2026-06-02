
// Retweet a tweet — run after navigating to the tweet page
(function() {
    // Check if already retweeted
    var unretweet = document.querySelector('[data-testid="unretweet"]');
    if (unretweet && unretweet.offsetParent !== null) {
        return 'ALREADY_RETWEETED';
    }
    var retweet = document.querySelector('[data-testid="retweet"]');
    if (retweet) {
        retweet.click();
        // Wait for confirm button, then click
        setTimeout(function() {
            var confirm = document.querySelector('[data-testid="retweetConfirm"]');
            if (confirm) confirm.click();
        }, 1000);
        return 'RETWEET_CLICKED';
    }
    return 'NO_RETWEET_BUTTON';
})()
