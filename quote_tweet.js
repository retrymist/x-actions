
// Quote tweet — opens retweet menu, clicks Quote, types text, posts
(function() {
    var retweet = document.querySelector('[data-testid="retweet"]');
    if (retweet) {
        retweet.click();
        setTimeout(function() {
            // Find "Quote" menu item
            var menuItems = document.querySelectorAll('[role="menuitem"]');
            for (var i = 0; i < menuItems.length; i++) {
                if (menuItems[i].textContent.toLowerCase().includes('quote')) {
                    menuItems[i].click();
                    return 'QUOTE_OPENED';
                }
            }
        }, 500);
        return 'RETWEET_MENU_CLICKED';
    }
    return 'NO_RETWEET_BUTTON';
})()
