from instaloader import Instaloader, Profile

L = Instaloader()

USER = 'vanzoforyou'
profile = Profile.from_username(L.context, USER)
print(profile)

post_sorted_by_date = sorted(profile.get_posts(), key=lambda post: post.date)

for post in post_sorted_by_date:
    print(post.date)